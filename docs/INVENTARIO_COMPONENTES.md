# CarpetaZ: inventario de componentes de terceros

Responde a los puntos 4.4 (Gestión de dependencias) y 5 (Inventario de componentes de terceros) de los *Lineamientos Técnicos para Soluciones Informáticas Contratadas* v1.2 del MIEM.

Relevado el 1 de diciembre de 2026 sobre la instalación que corre en la PC de Manuel (`documentos_locales\.venv`).

## 1. Plataforma

| Componente | Versión instalada | Licencia | Soporte del fabricante | Uso en CarpetaZ |
|---|---|---|---|---|
| Python (CPython) | 3.12.10 | PSF License 2.0 (permisiva) | Rama 3.12 con parches de seguridad hasta octubre de 2028 | Lenguaje y biblioteca estándar: servidor HTTP (`http.server`), SQLite (`sqlite3`), hashing (`hashlib`), hilos |
| SQLite | 3.53.x (la que trae Python) | Dominio público | Activo | Base de datos de la aplicación |
| Windows 10/11 o Windows Server | La del equipo | Comercial (Microsoft) | Según la edición | Sistema operativo. Hace falta para `explorer.exe` y para leer los `.doc` por COM |
| Microsoft Word (opcional) | La instalada | Comercial (Microsoft 365 / Office) | Según la edición | Lee archivos Word 2003 `.doc` por automatización COM. Si no está, esos archivos no se previsualizan |

**Versión mínima de Python: 3.12.** `setup.bat` y `pyproject.toml` la exigen (Python 3.10 quedó sin soporte en octubre de 2026 y 3.11 lo pierde en octubre de 2027). Conviene aplicar el último parche de la rama 3.12.

## 2. Bibliotecas Python (`requirements.txt`)

| Paquete | Rango declarado | Versión instalada | Licencia | Para qué se usa | Dónde |
|---|---|---|---|---|---|
| PyMuPDF (`pymupdf`) | `>=1.24,<2` | 1.28.2 | **AGPL-3.0 o licencia comercial de Artifex** | Leer el texto de los PDF de autorizaciones y licencias, y previsualizar | `documents.py`, `extraction.py`, `routes/entities.py` |
| openpyxl | `>=3.1,<4` | 3.1.5 | MIT | Leer las planillas de planificación y generar los Excel exportados | `inspection_planning.py`, `routes/inspections.py`, `routes/workflows.py`, `routes/records.py`, `routes/planning.py` |
| pywin32 | `>=306` (solo Windows) | 312 | PSF-2.0 | Automatizar Microsoft Word por COM para leer `.doc` | `documents.py` |

Dependencias transitivas:

| Paquete | Versión | Licencia | La trae |
|---|---|---|---|
| et_xmlfile | 2.0.0 | MIT | openpyxl |
| pip | 26.3 | MIT | Herramienta de instalación (no la usa la aplicación) |

Solo para desarrollo (`requirements-dev.txt`, no se instala en el servidor):

| Paquete | Versión | Licencia | Uso |
|---|---|---|---|
| ruff | 0.17.6 | MIT | Revisión estática del código (`pyproject.toml`) |

La interfaz web (`static/`) no usa bibliotecas, frameworks ni fuentes de terceros: es HTML, CSS y JavaScript propios, sin CDN. Las pruebas (`tests/`) usan solo `unittest` de la biblioteca estándar y Node.js para cinco pruebas `.mjs` de la interfaz.

## 3. Observaciones para IT

1. **Licencia de PyMuPDF.** La AGPL-3.0 obliga a ofrecer el código fuente a quienes usan el programa a través de la red. Como CarpetaZ es interna y su código es del MIEM, en la práctica es probable que no tenga impacto, pero **el área legal o de IT tiene que validarlo**. Hay dos alternativas: comprar la licencia comercial de Artifex o cambiar a una biblioteca con licencia permisiva (por ejemplo `pypdf`, BSD, o `pdfplumber`/`pdfminer.six`, MIT). Cambiar de biblioteca implica tocar la extracción y la previsualización, y volver a probarlas.
2. **Versiones fijadas.** `requirements-lock.txt` tiene las versiones exactas de esta tabla y `setup.bat` instala desde ahí, así que todas las instalaciones quedan iguales (punto 4.9). `requirements.txt` conserva los rangos aceptados como referencia para actualizar.
3. **Servidor HTTP de la biblioteca estándar.** La documentación de Python advierte que `http.server` no se recomienda para producción porque solo implementa controles de seguridad básicos. Por eso el diseño exige publicarlo detrás de un proxy inverso con HTTPS (ver la Guía de seguridad, §7.1). Si IT lo pide, se puede migrar a un servidor WSGI mantenido (por ejemplo `waitress`, licencia ZPL 2.1).
4. **Automatización de Word.** Microsoft no recomienda automatizar Office desde servicios sin escritorio. Es una decisión pendiente de IT (Guía de seguridad, §7.4).
5. **Revisión periódica.** Revisar avisos de seguridad de Python, PyMuPDF, openpyxl y pywin32 al menos cada seis meses, y en cada actualización de la aplicación ejecutar `pip list --outdated`.

## 4. Servicios externos e integraciones

CarpetaZ no llama a servicios externos ni a APIs de terceros, no envía datos a Internet y no usa identidad gub.uy ni Active Directory. Lo único que necesita fuera de su carpeta es acceso de lectura a las tres carpetas compartidas de documentos (`DOCUMENT_ROOT`, `ENTITY_ROOT`, `PLANNING_ROOT`).
