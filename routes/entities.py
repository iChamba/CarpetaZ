import mimetypes
import json
import os
import re
import subprocess
import threading
import time
import unicodedata
from calendar import monthrange
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

import pymupdf

from catalog import catalog_status, iter_tree_files, parse_pagination
from database import connect_db
from documents import (
    extract_docx_tables, extract_legacy_doc_content, extract_legacy_doc_text,
    parse_docx, safe_relative_path, word_session,
)
from extraction import extract_license_details, extract_license_technical_tables, extract_operation_license
from settings import ALLOWED_EXTENSIONS, AppError, APP_DATA, ENTITY_ROOT, INDEX_STATE, INDEX_STATE_LOCK

IMPORTABLE_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt"}
PREVIEWABLE_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt", ".jpg", ".jpeg", ".png"}
ENTITY_IMPORT_LOCK = threading.Lock()
# Recorrer la carpeta compartida es lento; el árbol de instituciones se reutiliza
# hasta que termina una nueva actualización del catálogo.
ENTITY_AREAS_CACHE_LOCK = threading.Lock()
ENTITY_AREAS_CACHE: dict = {"key": None, "value": None, "expires": None}
# Un recorrido con ubicaciones inaccesibles se reutiliza solo este tiempo y después se
# reintenta; sin esto cada pantalla de entidades recorría toda la carpeta otra vez.
PARTIAL_AREAS_SECONDS = 60
ENTITY_IMPORT_STATE_LOCK = threading.Lock()
ENTITY_IMPORT_STATE = {
    "has_run": False,
    "running": False,
    "total": 0,
    "processed": 0,
    "imported": 0,
    "updated": 0,
    "without_text": 0,
    "without_license": 0,
    "errors": 0,
    "error_details": [],
    "message": "Importación de licencias sin iniciar",
}


def _is_operation_license_file(name: str) -> bool:
    return name.casefold().startswith("lo")


def _is_technical_opinion_file(name: str) -> bool:
    return name.casefold().startswith("dt")


def _operation_license_status(expiry_value: str | None) -> str:
    expiry_date = None
    for pattern in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            expiry_date = datetime.strptime(expiry_value or "", pattern).date()
            break
        except ValueError:
            continue
    if not expiry_date:
        return "unknown"

    today = date.today()
    if expiry_date < today:
        return "expired"
    target_month = today.month + 2
    target_year = today.year + (target_month - 1) // 12
    target_month = (target_month - 1) % 12 + 1
    threshold = today.replace(
        year=target_year,
        month=target_month,
        day=min(today.day, monthrange(target_year, target_month)[1]),
    )
    return "soon" if expiry_date <= threshold else "valid"


def _entity_name_key(name: str) -> str:
    return unicodedata.normalize("NFKC", name).strip().casefold()


def _catalog_path_bounds(relative_path: str) -> tuple[str, str]:
    prefix = relative_path.rstrip("/") + "/"
    return prefix, prefix + "\U0010ffff"


def _entity_file_groups(connection, relative_path: str, lower: str, upper: str) -> list[dict]:
    rows = connection.execute(
        "SELECT folder, COUNT(*) AS document_count FROM ("
        "SELECT CASE WHEN instr(relative_path, '/') = 0 THEN '' "
        "ELSE substr(relative_path, 1, instr(relative_path, '/') - 1) END AS folder "
        "FROM (SELECT substr(path, length(?) + 2) AS relative_path "
        "FROM file_catalog WHERE root = 'entities' AND path >= ? AND path < ?)"
        ") GROUP BY folder "
        "ORDER BY CASE WHEN folder = '' THEN 0 ELSE 1 END, folder COLLATE NOCASE",
        (relative_path, lower, upper),
    ).fetchall()
    return [{
        "name": row["folder"],
        "document_count": row["document_count"],
        "is_root": not row["folder"],
    } for row in rows]


def _is_numbered_division(name: str) -> bool:
    return bool(re.match(r"^\s*\d+(?:[.)-]\s*|\s+)\S", name))


def _entity_areas() -> tuple[list[dict[str, str | Path]], int]:
    with INDEX_STATE_LOCK:
        generation = INDEX_STATE.get("catalog_generation", 0)
    key = (str(ENTITY_ROOT), str(APP_DATA), generation)
    with ENTITY_AREAS_CACHE_LOCK:
        expires = ENTITY_AREAS_CACHE.get("expires")
        if ENTITY_AREAS_CACHE["key"] == key and (expires is None or time.monotonic() < expires):
            areas, warnings = ENTITY_AREAS_CACHE["value"]
            return list(areas), warnings
    areas, warnings = _scan_entity_areas()
    with ENTITY_AREAS_CACHE_LOCK:
        ENTITY_AREAS_CACHE["key"] = key
        ENTITY_AREAS_CACHE["value"] = (areas, warnings)
        ENTITY_AREAS_CACHE["expires"] = (
            time.monotonic() + PARTIAL_AREAS_SECONDS if warnings else None
        )
    return list(areas), warnings


def _scan_entity_areas() -> tuple[list[dict[str, str | Path]], int]:
    if not ENTITY_ROOT.is_dir():
        raise FileNotFoundError("No se encontró la carpeta de entidades usuarias.")

    warnings = 0

    def directories(folder: Path) -> list[Path]:
        nonlocal warnings
        try:
            with os.scandir(folder) as entries:
                return sorted(
                    (
                        Path(entry.path)
                        for entry in entries
                        if not entry.name.startswith(".")
                        and entry.is_dir(follow_symlinks=False)
                    ),
                    key=lambda path: path.name.casefold(),
                )
        except OSError:
            warnings += 1
            return []

    areas: list[dict[str, str | Path]] = []
    app_data = os.path.normcase(str(APP_DATA))

    def is_entity(children: list[Path]) -> bool:
        return bool(children) and sum(
            _is_numbered_division(folder.name) for folder in children
        ) > len(children) / 2

    def walk(folder: Path, practice: str, ancestors: list[str]) -> None:
        if os.path.normcase(os.path.abspath(folder)) == app_data:
            return
        children = directories(folder)
        if is_entity(children):
            areas.append({
                "practice": practice,
                "department": ancestors[0] if ancestors else "",
                "locality": ancestors[1] if len(ancestors) > 1 else "",
                "institution": folder.name,
                "path": folder,
                "relative_path": folder.relative_to(ENTITY_ROOT).as_posix(),
            })
            return
        if len(ancestors) >= 4:
            return
        for child in children:
            walk(child, practice, ancestors + [folder.name])

    for practice_folder in directories(ENTITY_ROOT):
        for child in directories(practice_folder):
            if child.name.lstrip().startswith("-"):
                continue
            walk(child, practice_folder.name, [])
    return areas, warnings


def _entity_area_folder(relative_path: object) -> Path:
    if (
        not isinstance(relative_path, str)
        or not relative_path
        or "\x00" in relative_path
    ):
        raise ValueError("La ruta de la institución no es válida.")
    relative = Path(relative_path)
    if (
        relative.is_absolute()
        # Práctica + hasta 4 carpetas intermedias + institución, igual que el escaneo.
        or not 2 <= len(relative.parts) <= 6
        or any(part in {"", ".", ".."} for part in relative.parts)
    ):
        raise ValueError("La ruta de la institución no es válida.")
    folder = ENTITY_ROOT / relative
    current = ENTITY_ROOT
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("No se permiten carpetas de institución que sean enlaces.")
    resolved_root = ENTITY_ROOT.resolve()
    resolved = folder.resolve(strict=True)
    try:
        common = os.path.commonpath((str(resolved_root), str(resolved)))
    except ValueError as exc:
        raise ValueError("La carpeta está fuera de la raíz de entidades usuarias.") from exc
    if os.path.normcase(common) != os.path.normcase(str(resolved_root)):
        raise ValueError("La carpeta está fuera de la raíz de entidades usuarias.")
    if not resolved.is_dir() or os.path.normcase(str(resolved)) == os.path.normcase(str(APP_DATA)):
        raise FileNotFoundError
    return resolved


def _entity_files(folder: Path) -> tuple[list[Path], int]:
    files: list[Path] = []
    warnings = 0

    def on_error(_error: OSError) -> None:
        nonlocal warnings
        warnings += 1

    for entry in iter_tree_files(folder, on_error):
        path = Path(entry.path)
        if path.suffix.lower() in ALLOWED_EXTENSIONS:
            files.append(path)
    files.sort(key=lambda path: path.as_posix().casefold())
    return files, warnings


def _extract_license_content(path: Path) -> tuple[str, list[dict]]:
    extension = path.suffix.lower()
    if extension == ".pdf":
        text_parts = []
        tables = []
        with pymupdf.open(path) as document:
            for page in document:
                page_text = page.get_text("text", sort=True)
                text_parts.append(page_text)
                if not re.search(r"equipos?|sistemas?|fuentes?", page_text, re.IGNORECASE):
                    continue
                blocks = page.get_text("blocks")
                for table in page.find_tables().tables:
                    preceding = [
                        block for block in blocks
                        if 0 <= table.bbox[1] - block[3] <= 40
                    ]
                    context = max(preceding, key=lambda block: block[3])[4] if preceding else ""
                    tables.append((context, table.extract()))
        text = "\n".join(text_parts)
    elif extension == ".doc":
        text, tables = extract_legacy_doc_content(path)
    elif extension == ".docx":
        text, tables = parse_docx(path), extract_docx_tables(path)
    elif extension == ".txt":
        text, tables = path.read_text(encoding="utf-8-sig"), []
    else:
        raise ValueError("La extracción de licencias está disponible para PDF, DOC, DOCX y TXT.")
    return text, extract_license_technical_tables(tables)


def _save_license(
    relative: str, license_number: str, details: dict[str, str] | None = None,
    technical_tables: list[dict] | None = None,
) -> bool:
    details = details or {}
    connection = connect_db()
    try:
        previous = connection.execute(
            "SELECT license_number FROM entity_licenses WHERE source_path = ?",
            (relative,),
        ).fetchone()
        connection.execute(
            "INSERT INTO entity_licenses(source_path, created_at, license_number, "
            "representative, authorization_number, issue_date, expiry_date, technical_tables) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(source_path) DO UPDATE SET "
            "created_at = excluded.created_at, license_number = excluded.license_number, "
            "representative = excluded.representative, "
            "authorization_number = excluded.authorization_number, "
            "issue_date = excluded.issue_date, expiry_date = excluded.expiry_date, "
            "technical_tables = COALESCE(excluded.technical_tables, entity_licenses.technical_tables)",
            (
                relative,
                datetime.now().isoformat(timespec="seconds"),
                license_number,
                details.get("representative", ""),
                details.get("authorization_number", ""),
                details.get("issue_date", ""),
                details.get("expiry_date", ""),
                json.dumps(technical_tables, ensure_ascii=False) if technical_tables is not None else None,
            ),
        )
        connection.commit()
        return previous is not None
    finally:
        connection.close()


def _parse_card_date(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%d/%m/%Y")
    except ValueError:
        return datetime.min


def _build_license_cards(rows) -> list[dict]:
    groups: dict[str, list] = {}
    for row in rows:
        groups.setdefault(row["license_number"], []).append(row)
    cards = []
    for number, sources in groups.items():
        # El documento de la licencia (con vencimiento) y el más reciente aportan los datos.
        ordered = sorted(
            sources,
            key=lambda row: (
                bool(row["expiry_date"]),
                _parse_card_date(row["issue_date"]),
                row["path"].casefold(),
            ),
            reverse=True,
        )

        def pick(field: str) -> str:
            return next((row[field] for row in ordered if row[field]), "")  # noqa: B023 (se usa dentro de la misma vuelta)

        cards.append({
            "license_number": number,
            "representative": pick("representative"),
            "authorization_number": pick("authorization_number"),
            "issue_date": pick("issue_date"),
            "expiry_date": pick("expiry_date"),
            "technical_tables": [
                {**table, "source_path": row["path"], "source_name": row["name"]}
                for row in ordered if row["technical_tables"] is not None
                for table in json.loads(row["technical_tables"])
            ],
            "technical_tables_pending": sum(row["technical_tables"] is None for row in ordered),
            "source_path": ordered[0]["path"],
            "documents": [
                {"path": row["path"], "name": row["name"]}
                for row in sorted(sources, key=lambda row: row["path"].casefold())
            ],
        })
    return cards


def _authorization_folders(area_folder: Path) -> list[Path]:
    try:
        with os.scandir(area_folder) as entries:
            return [
                Path(entry.path)
                for entry in entries
                if entry.is_dir(follow_symlinks=False)
                and re.match(
                    r"^\s*0*1\s*[.)-]?\s*autorizaci[oó]n",
                    unicodedata.normalize("NFKC", entry.name),
                    re.IGNORECASE,
                )
            ]
    except OSError:
        return []


def _entity_import_worker(incremental: bool = False) -> None:
    # Una sola instancia de Word para todos los .doc de la revisión.
    with word_session():
        _run_entity_import(incremental)


def _license_is_current(relative: str, path: Path) -> bool:
    """Criterio anterior (por fecha), solo para licencias procesadas antes de existir
    entity_license_import_cache: True si se procesó (con tablas) después de modificarse."""
    connection = connect_db()
    try:
        row = connection.execute(
            "SELECT created_at, technical_tables FROM entity_licenses WHERE source_path = ?",
            (relative,),
        ).fetchone()
    finally:
        connection.close()
    if row is None or row["technical_tables"] is None:
        return False
    try:
        processed_at = datetime.fromisoformat(row["created_at"])
    except ValueError:
        return False
    return datetime.fromtimestamp(path.stat().st_mtime) < processed_at


def _run_entity_import(incremental: bool = False) -> None:
    try:
        files: list[Path] = []
        errors: list[str] = []
        areas, area_warnings = _scan_entity_areas()
        if area_warnings:
            errors.append(f"{area_warnings} ubicación(es) inaccesibles al buscar instituciones")
        for area in areas:
            for folder in _authorization_folders(Path(area["path"])):
                entity_files, warnings = _entity_files(folder)
                files.extend(
                    path for path in entity_files
                    if path.suffix.lower() in IMPORTABLE_EXTENSIONS
                    and _is_operation_license_file(path.name)
                    and not path.name.startswith("~$")
                )
                if warnings:
                    errors.append(
                        f"{area['relative_path']}: {warnings} ubicación(es) inaccesibles"
                    )
        files.sort(key=lambda path: path.as_posix().casefold())
        with ENTITY_IMPORT_STATE_LOCK:
            ENTITY_IMPORT_STATE.update({
                "total": len(files),
                "processed": 0,
                "imported": 0,
                "updated": 0,
                "without_text": 0,
                "without_license": 0,
                "unchanged": 0,
                "errors": len(errors),
                "error_details": errors[:20],
                "message": "Buscando licencias de operación",
            })

        cache = connect_db()
        try:
            cached_files = {
                row["path"]: (row["size"], row["modified_ns"], row["outcome"])
                for row in cache.execute(
                    "SELECT path, size, modified_ns, outcome FROM entity_license_import_cache"
                )
            }
            saved_licenses = {
                row["source_path"] for row in cache.execute(
                    "SELECT source_path FROM entity_licenses WHERE technical_tables IS NOT NULL"
                )
            }
        finally:
            cache.close()

        def remember(relative: str, stat, outcome: str) -> None:
            connection = connect_db()
            try:
                connection.execute(
                    "INSERT INTO entity_license_import_cache (path, size, modified_ns, outcome) "
                    "VALUES (?, ?, ?, ?) ON CONFLICT(path) DO UPDATE SET size = excluded.size, "
                    "modified_ns = excluded.modified_ns, outcome = excluded.outcome",
                    (relative, stat.st_size, stat.st_mtime_ns, outcome),
                )
                connection.commit()
            finally:
                connection.close()

        for path in files:
            relative = path.relative_to(ENTITY_ROOT).as_posix()
            try:
                safe_path, relative = safe_relative_path(relative, ENTITY_ROOT)
                # Se toma antes de leer: si el archivo cambia durante la lectura, la
                # próxima revisión lo vuelve a leer.
                stat = safe_path.stat()
                if incremental:
                    cached = cached_files.get(relative)
                    if cached is None and _license_is_current(relative, safe_path):
                        remember(relative, stat, "license")
                        cached = (stat.st_size, stat.st_mtime_ns, "license")
                    if cached and cached[:2] == (stat.st_size, stat.st_mtime_ns) and (
                        cached[2] != "license" or relative in saved_licenses
                    ):
                        with ENTITY_IMPORT_STATE_LOCK:
                            ENTITY_IMPORT_STATE["unchanged"] += 1
                            if cached[2] in ("without_text", "without_license"):
                                ENTITY_IMPORT_STATE[cached[2]] += 1
                        continue
                text, technical_tables = _extract_license_content(safe_path)
                if not text.strip():
                    remember(relative, stat, "without_text")
                    with ENTITY_IMPORT_STATE_LOCK:
                        ENTITY_IMPORT_STATE["without_text"] += 1
                    continue
                license_number = (
                    extract_operation_license(path.name) or extract_operation_license(text)
                )
                if not license_number:
                    remember(relative, stat, "without_license")
                    with ENTITY_IMPORT_STATE_LOCK:
                        ENTITY_IMPORT_STATE["without_license"] += 1
                    continue
                updated = _save_license(
                    relative, license_number, extract_license_details(text), technical_tables,
                )
                remember(relative, stat, "license")
                with ENTITY_IMPORT_STATE_LOCK:
                    ENTITY_IMPORT_STATE["updated" if updated else "imported"] += 1
            except Exception as exc:
                with ENTITY_IMPORT_STATE_LOCK:
                    ENTITY_IMPORT_STATE["errors"] += 1
                    if len(ENTITY_IMPORT_STATE["error_details"]) < 20:
                        ENTITY_IMPORT_STATE["error_details"].append(f"{relative}: {exc}")
            finally:
                with ENTITY_IMPORT_STATE_LOCK:
                    ENTITY_IMPORT_STATE["processed"] += 1
                    ENTITY_IMPORT_STATE["message"] = (
                        f"Revisados {ENTITY_IMPORT_STATE['processed']} "
                        f"de {ENTITY_IMPORT_STATE['total']} archivos"
                    )
        with ENTITY_IMPORT_STATE_LOCK:
            ENTITY_IMPORT_STATE["message"] = "Revisión de licencias finalizada"
    except Exception as exc:
        with ENTITY_IMPORT_STATE_LOCK:
            ENTITY_IMPORT_STATE["errors"] += 1
            ENTITY_IMPORT_STATE["message"] = f"No se pudo completar la importación: {exc}"
            if len(ENTITY_IMPORT_STATE["error_details"]) < 20:
                ENTITY_IMPORT_STATE["error_details"].append(str(exc))
    finally:
        with ENTITY_IMPORT_STATE_LOCK:
            ENTITY_IMPORT_STATE["running"] = False
        ENTITY_IMPORT_LOCK.release()


def _reset_entity_import_state() -> None:
    with ENTITY_IMPORT_STATE_LOCK:
        ENTITY_IMPORT_STATE.update({
            "has_run": True,
            "running": True,
            "total": 0,
            "processed": 0,
            "imported": 0,
            "updated": 0,
            "without_text": 0,
            "without_license": 0,
            "unchanged": 0,
            "errors": 0,
            "error_details": [],
            "message": "Preparando revisión de licencias",
        })


def run_entity_import_now(incremental: bool = True) -> bool:
    """Ejecuta la revisión de licencias en el hilo actual. Con incremental, omite
    las licencias que no cambiaron desde que se procesaron. Devuelve False si no
    se ejecutó (ya hay una en curso o no existe la carpeta)."""
    if not ENTITY_ROOT.is_dir() or not ENTITY_IMPORT_LOCK.acquire(blocking=False):
        return False
    _reset_entity_import_state()
    _entity_import_worker(incremental)  # Libera el bloqueo al terminar.
    return True


class EntityRoutes:
    def list_entity_licenses(self, params: dict[str, list[str]]) -> None:
        offset, limit = parse_pagination(params)
        areas, warnings = _entity_areas()
        areas_by_path = {area["relative_path"]: area for area in areas}
        connection = connect_db()
        try:
            rows = connection.execute(
                "SELECT license.license_number, license.representative, "
                "license.authorization_number, license.issue_date, license.expiry_date, "
                "license.technical_tables, "
                "file.path, file.name FROM file_catalog AS file "
                "JOIN entity_licenses AS license ON license.source_path = file.path "
                "WHERE file.root = 'entities' AND substr(upper(file.name), 1, 2) = 'LO'"
            ).fetchall()
        finally:
            connection.close()

        grouped = {}
        practice_names = {}
        for row in rows:
            parts = row["path"].split("/")
            area = next(
                (areas_by_path["/".join(parts[:index])]
                 for index in range(len(parts) - 1, 0, -1)
                 if "/".join(parts[:index]) in areas_by_path),
                None,
            )
            if area is None:
                continue
            key = (_entity_name_key(area["practice"]), _entity_name_key(area["institution"]))
            group = grouped.setdefault(key, {
                "practice": practice_names.setdefault(key[0], area["practice"]),
                "institution": area["institution"],
                "rows": [],
            })
            group["rows"].append(dict(row))

        items = []
        summary = {"valid": 0, "soon": 0, "expired": 0, "unknown": 0}
        for group in grouped.values():
            for card in _build_license_cards(group["rows"]):
                status = _operation_license_status(card["expiry_date"])
                summary[status] += 1
                items.append({
                    "practice": group["practice"],
                    "institution": group["institution"],
                    "status": status,
                    **card,
                })
        items.sort(key=lambda item: (
            _entity_name_key(item["practice"]),
            _entity_name_key(item["institution"]),
            item["license_number"].casefold(),
        ))
        self.send_json({
            "items": items[offset:offset + limit],
            "total": len(items),
            "summary": summary,
            "offset": offset,
            "limit": limit,
            "warnings": warnings + catalog_status()["errors"],
            "catalog": catalog_status(),
        })

    def list_entities(self, params: dict[str, list[str]]) -> None:
        query = params.get("q", [""])[0].strip().casefold()
        practice_filter = _entity_name_key(params.get("practice", [""])[0])
        department_filter = _entity_name_key(params.get("department", [""])[0])
        locality_filter = _entity_name_key(params.get("locality", [""])[0])
        license_filter = params.get("license", [""])[0]
        status_filter = params.get("status", [""])[0]
        offset, limit = parse_pagination(params)
        areas, warnings = _entity_areas()
        areas_by_path = {area["relative_path"]: area for area in areas}
        # Contadores por área: document_count, imported_count, has_license, estados.
        area_counts = {path: [0, 0, False, set()] for path in areas_by_path}
        connection = connect_db()
        try:
            rows = connection.execute(
                "SELECT file.path, substr(upper(file.name), 1, 2) = 'LO' AS is_license, "
                "license.source_path, license.expiry_date "
                "FROM file_catalog AS file LEFT JOIN entity_licenses AS license "
                "ON license.source_path = file.path "
                "WHERE file.root = 'entities'"
            ).fetchall()
        finally:
            connection.close()
        for row in rows:
            parts = row["path"].split("/")
            counts = next(
                (area_counts["/".join(parts[:index])]
                 for index in range(len(parts) - 1, 0, -1)
                 if "/".join(parts[:index]) in area_counts),
                None,
            )
            if counts is None:
                continue
            counts[0] += 1
            if row["is_license"]:
                counts[2] = True
                if row["source_path"] is None:
                    counts[3].add("pending")
                else:
                    counts[1] += 1
                    counts[3].add(_operation_license_status(row["expiry_date"]))

        entities: dict[str, dict] = {}
        for area in areas:
            key = _entity_name_key(area["institution"])
            entity = entities.setdefault(key, {
                "name": area["institution"],
                "document_count": 0,
                "imported_count": 0,
                "has_license": False,
                "license_statuses": set(),
                "practices": set(),
                "departments": set(),
                "localities": set(),
                "area_count": 0,
            })
            document_count, imported_count, has_license, license_statuses = (
                area_counts[area["relative_path"]]
            )
            entity["document_count"] += document_count
            entity["area_count"] += 1
            entity["has_license"] = entity["has_license"] or has_license
            entity["license_statuses"].update(license_statuses)
            entity["practices"].add(area["practice"])
            entity["departments"].add(area["department"])
            if area["locality"]:
                entity["localities"].add(area["locality"])
            entity["imported_count"] += imported_count

        items = []
        practices = set()
        departments = set()
        localities = set()
        for entity in entities.values():
            entity["practices"] = sorted(entity["practices"], key=str.casefold)
            entity["departments"] = sorted(entity["departments"], key=str.casefold)
            entity["localities"] = sorted(entity["localities"], key=str.casefold)
            entity["license_statuses"] = sorted(entity["license_statuses"])
            practices.update(entity["practices"])
            departments.update(entity["departments"])
            localities.update(entity["localities"])
            search_text = " ".join(
                [
                    entity["name"],
                    *entity["practices"],
                    *entity["departments"],
                    *entity["localities"],
                ]
            ).casefold()
            if query and query not in search_text:
                continue
            if practice_filter and practice_filter not in {
                _entity_name_key(value) for value in entity["practices"]
            }:
                continue
            if department_filter and department_filter not in {
                _entity_name_key(value) for value in entity["departments"]
            }:
                continue
            if locality_filter and locality_filter not in {
                _entity_name_key(value) for value in entity["localities"]
            }:
                continue
            if license_filter == "with" and not entity["has_license"]:
                continue
            if license_filter == "without" and entity["has_license"]:
                continue
            if status_filter and status_filter not in entity["license_statuses"]:
                continue
            items.append(entity)
        items.sort(key=lambda entity: entity["name"].casefold())
        total = len(items)
        if params.get("all", [""])[0] == "1":
            offset, limit = 0, total
        self.send_json({
            "items": items[offset:offset + limit],
            "total": total,
            "offset": offset,
            "limit": limit,
            "practices": sorted(practices, key=str.casefold),
            "departments": sorted(departments, key=str.casefold),
            "localities": sorted(localities, key=str.casefold),
            "warnings": warnings + catalog_status()["errors"],
            "catalog": catalog_status(),
        })

    def get_entity(self, params: dict[str, list[str]]) -> None:
        name = params.get("name", [""])[0]
        if not name or "/" in name or "\\" in name:
            raise ValueError("La institución indicada no es válida.")
        areas, warnings = _entity_areas()
        matched_areas = [
            area for area in areas
            if _entity_name_key(area["institution"]) == _entity_name_key(name)
        ]
        if not matched_areas:
            raise FileNotFoundError
        requested_area = params.get("area", [""])[0]
        if requested_area:
            area = next(
                (item for item in matched_areas if item["relative_path"] == requested_area),
                None,
            )
            if area is None:
                raise ValueError("El área solicitada no pertenece a esta institución.")
            lower, upper = _catalog_path_bounds(requested_area)
            connection = connect_db()
            try:
                if params.get("folders_only", [""])[0] == "1":
                    folders = _entity_file_groups(
                        connection,
                        requested_area,
                        lower,
                        upper,
                    )
                    return self.send_json({
                        "folders": folders,
                        "total": sum(folder["document_count"] for folder in folders),
                    })

                offset, limit = parse_pagination(params, default_limit=50, max_limit=100)
                root_only = params.get("root", [""])[0] == "1"
                if root_only and "folder" in params:
                    raise ValueError("La carpeta solicitada no es válida.")
                conditions = [
                    "root = 'entities'",
                    "path >= ?",
                    "path < ?",
                ]
                file_conditions = [
                    "file.root = 'entities'",
                    "file.path >= ?",
                    "file.path < ?",
                ]
                values: list[object] = [lower, upper]
                if root_only:
                    conditions.append("instr(substr(path, length(?) + 2), '/') = 0")
                    file_conditions.append(
                        "instr(substr(file.path, length(?) + 2), '/') = 0"
                    )
                    values.append(requested_area)
                elif "folder" in params:
                    folder = params.get("folder", [""])[0]
                    if (
                        not folder
                        or folder in {".", ".."}
                        or "/" in folder
                        or "\\" in folder
                        or "\x00" in folder
                    ):
                        raise ValueError("La subcarpeta solicitada no es válida.")
                    group_lower, group_upper = _catalog_path_bounds(
                        f"{requested_area}/{folder}"
                    )
                    conditions[1] = "path >= ?"
                    conditions[2] = "path < ?"
                    file_conditions[1] = "file.path >= ?"
                    file_conditions[2] = "file.path < ?"
                    values[0:2] = [group_lower, group_upper]
                where = " AND ".join(conditions)
                file_where = " AND ".join(file_conditions)
                total = connection.execute(
                    f"SELECT COUNT(*) FROM file_catalog WHERE {where}",
                    values,
                ).fetchone()[0]
                rows = connection.execute(
                    "SELECT file.path, file.name, file.extension, file.size, "
                    "file.modified_ns, file.created_ns, license.license_number "
                    "FROM file_catalog AS file LEFT JOIN entity_licenses AS license "
                    "ON license.source_path = file.path WHERE "
                    + file_where
                    + " "
                    "ORDER BY file.path COLLATE NOCASE "
                    "LIMIT ? OFFSET ?",
                    (*values, limit, offset),
                ).fetchall()
            finally:
                connection.close()
            return self.send_json({
                "files": [{
                    "path": row["path"],
                    "name": row["name"],
                    "extension": row["extension"],
                    "size": row["size"],
                    "modified": datetime.fromtimestamp(row["modified_ns"] / 1_000_000_000)
                    .strftime("%Y-%m-%d %H:%M"),
                    "created": datetime.fromtimestamp(row["created_ns"] / 1_000_000_000)
                    .strftime("%Y-%m-%d %H:%M"),
                    "can_import": (
                        row["extension"] in IMPORTABLE_EXTENSIONS
                        and _is_operation_license_file(row["name"])
                    ),
                    "can_preview": row["extension"] in PREVIEWABLE_EXTENSIONS,
                    "is_technical_opinion": _is_technical_opinion_file(row["name"]),
                    "license_number": (
                        row["license_number"] or ""
                        if _is_operation_license_file(row["name"])
                        else ""
                    ),
                } for row in rows],
                "total": total,
                "offset": offset,
                "limit": limit,
            })

        connection = connect_db()
        try:
            area_counts = {}
            for area in matched_areas:
                lower, upper = _catalog_path_bounds(area["relative_path"])
                count = connection.execute(
                    "SELECT COUNT(*) AS document_count, "
                    "SUM(CASE WHEN license.source_path IS NOT NULL "
                    "AND substr(upper(file.name), 1, 2) = 'LO' THEN 1 ELSE 0 END) "
                    "AS imported_count FROM file_catalog AS file "
                    "LEFT JOIN entity_licenses AS license ON license.source_path = file.path "
                    "WHERE file.root = 'entities' AND file.path >= ? AND file.path < ?",
                    (lower, upper),
                ).fetchone()
                area_counts[area["relative_path"]] = (
                    count["document_count"],
                    count["imported_count"] or 0,
                )
                licenses = connection.execute(
                    "SELECT license.license_number, license.representative, "
                    "license.authorization_number, license.issue_date, license.expiry_date, "
                    "license.technical_tables, "
                    "file.path, file.name "
                    "FROM file_catalog AS file JOIN entity_licenses AS license "
                    "ON license.source_path = file.path "
                    "WHERE file.root = 'entities' AND file.path >= ? AND file.path < ? "
                    "AND substr(upper(file.name), 1, 2) = 'LO'",
                    (lower, upper),
                ).fetchall()
                technical_opinions = connection.execute(
                    "SELECT path, name, extension FROM file_catalog "
                    "WHERE root = 'entities' AND path >= ? AND path < ? "
                    "AND substr(upper(name), 1, 2) = 'DT' "
                    "ORDER BY path COLLATE NOCASE",
                    (lower, upper),
                ).fetchall()
                area_counts[area["relative_path"]] += (
                    sorted({row["license_number"] for row in licenses}),
                    [dict(row) for row in licenses],
                    [{
                        "path": row["path"],
                        "name": row["name"],
                        "can_preview": row["extension"] in PREVIEWABLE_EXTENSIONS,
                    } for row in technical_opinions],
                )
        finally:
            connection.close()

        practices: dict[str, dict] = {}
        departments: set[str] = set()
        localities: set[str] = set()
        document_count = 0
        imported_count = 0
        for area in matched_areas:
            (
                area_document_count,
                area_imported_count,
                area_licenses,
                area_cards,
                technical_opinions,
            ) = area_counts[area["relative_path"]]
            document_count += area_document_count
            imported_count += area_imported_count
            practice_key = _entity_name_key(area["practice"])
            practice = practices.setdefault(practice_key, {
                "name": area["practice"],
                "licenses": set(),
                "license_cards": [],
                "areas": [],
            })
            practice["licenses"].update(area_licenses)
            practice["license_cards"].extend(area_cards)
            practice["areas"].append({
                "department": area["department"],
                "locality": area["locality"],
                "path": area["relative_path"],
                "document_count": area_document_count,
                "imported_count": area_imported_count,
                "technical_opinions": technical_opinions,
                "licenses": area_licenses,
                "files": [],
            })
            departments.add(area["department"])
            if area["locality"]:
                localities.add(area["locality"])
        practice_items = []
        for practice in practices.values():
            practice["licenses"] = sorted(practice["licenses"])
            practice["license_cards"] = _build_license_cards(practice["license_cards"])
            practice["areas"].sort(
                key=lambda area: (
                    area["department"].casefold(),
                    area["locality"].casefold(),
                    area["path"].casefold(),
                )
            )
            practice_items.append(practice)
        practice_items.sort(key=lambda practice: practice["name"].casefold())
        self.send_json({
            "entity": {
                "name": matched_areas[0]["institution"],
                "document_count": document_count,
                "imported_count": imported_count,
                "practice_count": len(practice_items),
                "area_count": sum(len(practice["areas"]) for practice in practice_items),
                "departments": sorted(departments, key=str.casefold),
                "localities": sorted(localities, key=str.casefold),
            },
            "practices": practice_items,
            "warnings": warnings + catalog_status()["errors"],
            "catalog": catalog_status(),
        })

    def extract_entity_license(self, data: dict) -> None:
        relative = data.get("path")
        if not isinstance(relative, str):
            raise ValueError("Falta la ruta del archivo.")
        path, relative = safe_relative_path(relative, ENTITY_ROOT)
        if not _is_operation_license_file(path.name):
            return self.send_error_json(
                "Solo los archivos cuyo nombre comienza con LO son licencias de operación. "
                "Los archivos DT son dictámenes técnicos.",
                422,
            )
        text, technical_tables = _extract_license_content(path)
        if not text.strip():
            return self.send_error_json(
                "Este archivo no contiene texto utilizable. Si es un escaneo, se necesitaría OCR.",
                422,
            )
        license_number = (
            extract_operation_license(path.name) or extract_operation_license(text)
        )
        if not license_number:
            return self.send_error_json(
                "No se encontró una licencia con formato LO-X-XXXX-XXXX-XX en el documento.",
                422,
            )
        updated = _save_license(relative, license_number, extract_license_details(text), technical_tables)
        self.send_json({"path": relative, "license_number": license_number, "updated": updated})

    def start_entity_import(self) -> None:
        if not ENTITY_ROOT.is_dir():
            raise FileNotFoundError("No se encontró la carpeta de entidades usuarias.")
        if not ENTITY_IMPORT_LOCK.acquire(blocking=False):
            return self.send_error_json("La revisión de licencias ya está en curso.", 409)
        _reset_entity_import_state()
        try:
            threading.Thread(target=_entity_import_worker, daemon=True).start()
        except Exception:
            with ENTITY_IMPORT_STATE_LOCK:
                ENTITY_IMPORT_STATE["running"] = False
            ENTITY_IMPORT_LOCK.release()
            raise
        self.send_json({"started": True}, 202)

    def entity_import_status(self) -> None:
        with ENTITY_IMPORT_STATE_LOCK:
            state = dict(ENTITY_IMPORT_STATE)
            state["error_details"] = list(ENTITY_IMPORT_STATE["error_details"])
        self.send_json(state)

    def entity_preview(self, params: dict[str, list[str]]) -> None:
        path, _ = safe_relative_path(params.get("path", [""])[0], ENTITY_ROOT)
        extension = path.suffix.lower()
        if extension == ".docx":
            content = parse_docx(path).encode("utf-8")
            content_type = "text/plain; charset=utf-8"
        elif extension == ".doc":
            content = extract_legacy_doc_text(path).encode("utf-8")
            content_type = "text/plain; charset=utf-8"
        elif extension == ".txt":
            content = path.read_bytes()
            content_type = "text/plain; charset=utf-8"
        elif extension in {".pdf", ".jpg", ".jpeg", ".png"}:
            content = path.read_bytes()
            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        else:
            raise ValueError("Este formato no se puede previsualizar.")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Content-Disposition", f"inline; filename*=UTF-8''{quote(path.name)}")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def open_entity_location(self, data: dict) -> None:
        relative = data.get("path")
        if not isinstance(relative, str):
            raise ValueError("Falta la ruta del archivo.")
        if os.name != "nt":
            raise AppError("Abrir una ubicación en el Explorador requiere Windows.")
        path, relative = safe_relative_path(relative, ENTITY_ROOT)
        try:
            subprocess.Popen(["explorer.exe", "/select,", str(path)])
        except OSError as exc:
            raise AppError("No se pudo iniciar el Explorador de archivos.") from exc
        self.send_json({"opened": True, "path": relative}, 202)

    def open_entity_folder(self, data: dict) -> None:
        folder = _entity_area_folder(data.get("path"))
        if os.name != "nt":
            raise AppError("Abrir una carpeta en el Explorador requiere Windows.")
        try:
            subprocess.Popen(["explorer.exe", str(folder)])
        except OSError as exc:
            raise AppError("No se pudo iniciar el Explorador de archivos.") from exc
        self.send_json({
            "opened": True,
            "path": folder.relative_to(ENTITY_ROOT).as_posix(),
        }, 202)
