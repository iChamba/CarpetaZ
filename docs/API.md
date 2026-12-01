# CarpetaZ: documentación de la API

Responde a los puntos 4.6 (Documentar APIs e interfaces), 4.7 (Interfaces e integración: formatos, autenticación y ejemplos) y 5 (Documentación de APIs o interfaces) de los *Lineamientos Técnicos para Soluciones Informáticas Contratadas* v1.2 del MIEM.

Corresponde a la versión publicada en `main` el 27 de noviembre de 2026. La fuente de verdad es el despacho de rutas de `server.py` (`do_GET` y `do_POST`) y los módulos de `routes/`.

## 1. Alcance

Es una **API interna**: la usa solo la interfaz web de CarpetaZ (`static/js/`). No está pensada para que la consuman otros sistemas, no tiene versión en la URL y puede cambiar entre versiones de la aplicación. Si en el futuro otro sistema necesitara integrarse, habría que definir una API pública versionada.

## 2. Convenciones generales

| Tema | Detalle |
|---|---|
| URL base | `https://<nombre-interno>/` a través del proxy inverso. Internamente, `http://127.0.0.1:8765/` |
| Transporte | HTTPS en el proxy. La aplicación escucha HTTP solo en `127.0.0.1` |
| Métodos | `GET` para consultar y exportar, `POST` para cualquier cambio. No se usan `PUT`, `PATCH` ni `DELETE` |
| Formato de petición | `POST` con cuerpo JSON (`Content-Type: application/json`), un objeto. Tamaño máximo: 2 MB |
| Formato de respuesta | JSON UTF-8 (`application/json; charset=utf-8`) con `Cache-Control: no-store`. Las exportaciones devuelven Excel (`.xlsx`) y las vistas previas devuelven el archivo con su tipo |
| Parámetros de consulta | En la *query string* (`?name=...&offset=0&limit=100`) |
| Paginación | En los listados que la usan: `offset` (desde 0) y `limit` (por defecto 100, máximo 200). La respuesta incluye `items`, `total`, `offset` y `limit` |
| Fechas | Texto `AAAA-MM-DD`; horas `HH:MM`; marcas de tiempo ISO 8601 |
| Concurrencia | Los recursos editables (`inspections`, `planning_items`, `entity_profiles`) exigen el campo `version` que se leyó. Si otro usuario lo cambió antes, la respuesta es `409` |

### 2.1 Autenticación

1. `POST /api/login` con usuario y contraseña. Si son correctos, la respuesta trae la cookie `session` (`HttpOnly`, `SameSite=Strict`, `Path=/`, 12 horas; con `Secure` si `SESSION_COOKIE_SECURE=1`).
2. Todas las demás rutas `/api/...` exigen esa cookie. Sin sesión válida responden `401`.
3. `POST /api/logout` invalida la sesión en el servidor.

No hay tokens de API ni autenticación para sistemas: solo sesiones de usuario. Tras 5 intentos fallidos en 15 minutos la cuenta queda bloqueada 15 minutos (`429`).

### 2.2 Errores

Todas las respuestas de error tienen la forma `{"error": "mensaje para el usuario"}`. Los mensajes no incluyen detalles técnicos; el detalle queda en `servidor.log`.

| Código | Significado |
|---|---|
| 400 | Datos inválidos o faltantes |
| 401 | Sin sesión, o usuario y contraseña incorrectos |
| 403 | El rol del usuario no permite la acción |
| 404 | Ruta, archivo o registro inexistente |
| 409 | Conflicto: otro usuario modificó el registro, o ya hay una tarea igual en curso |
| 429 | Demasiados intentos fallidos de inicio de sesión |
| 500 | Error inesperado (registrado en el servidor) |

### 2.3 Roles

En las tablas, la columna **Permiso** usa estas abreviaturas. "Todos" significa cualquier usuario autenticado salvo Coordinación.

| Abreviatura | Quién |
|---|---|
| Admin | `role = admin` |
| Secretaría | `workflow_role = administracion` |
| Jefe Insp. | `workflow_role = jefe_inspeccion` |
| Inspector | `workflow_role = inspeccion` |
| Coordinación | `workflow_role = coordinacion`. **Solo** puede usar `GET /api/status`, `GET /api/session`, `GET /api/inspections`, `POST /api/inspections/action` (acción `coordinate_driver`) y `POST /api/account/password` |
| Etapa | Quien tiene asignado el trámite en su etapa actual (o su grupo), según el rol de la etapa |

## 3. Rutas públicas (sin sesión)

| Método y ruta | Descripción |
|---|---|
| `GET /` | Sin sesión devuelve `login.html`; con sesión, la aplicación (`index.html`) |
| `GET /login.css`, `GET /js/login.js` | Recursos de la página de inicio de sesión |
| `POST /api/login` | Inicia sesión. Cuerpo: `username`, `password` |

## 4. Sesión y cuenta

| Método y ruta | Permiso | Entrada | Respuesta |
|---|---|---|---|
| `GET /api/session` | Todos y Coordinación | Ninguna | `{"user": {...}}` con id, usuario, nombre, `role` y `workflow_role` |
| `GET /api/status` | Todos y Coordinación | Ninguna | Estado del catálogo, de la actualización automática y del último respaldo (`backup`) |
| `POST /api/logout` | Todos y Coordinación | Ninguna | `{"logged_out": true}` y borra la cookie |
| `POST /api/account/password` | Todos y Coordinación | `current_password`, `new_password`, `confirm_password` | `{"changed": true}`. Nueva contraseña de 12 a 256 caracteres. Cierra las otras sesiones de la cuenta |

## 5. Documentos y autorizaciones individuales (carpeta 4)

| Método y ruta | Permiso | Entrada | Respuesta |
|---|---|---|---|
| `GET /api/users` | Todos | `q`, `search_identity`, `status`, `practice`, `authorization`, `offset`, `limit` | Personas (carpetas de `DOCUMENT_ROOT`) con resumen de autorizaciones, paginadas |
| `GET /api/user` | Todos | `name` (carpeta de la persona) | Ficha con sus documentos y datos extraídos |
| `GET /api/files` | Todos | `q`, `ext`, `offset`, `limit` | Archivos del catálogo, paginados |
| `GET /api/preview` | Todos | `path` (relativa a `DOCUMENT_ROOT`) | El archivo para verlo en el navegador (`inline`). Las rutas que salen de la carpeta raíz se rechazan |
| `POST /api/open-location` | Todos | `path` | Abre el Explorador **en el servidor** con el archivo seleccionado. `202` |
| `POST /api/open-folder` | Todos | `name` | Abre la carpeta de la persona en el Explorador del servidor. `202` |
| `POST /api/catalog/refresh` | Todos | Ninguna | Relee las carpetas en segundo plano. `202`, o `409` si ya hay una en curso |

## 6. Datos extraídos

| Método y ruta | Permiso | Entrada | Respuesta |
|---|---|---|---|
| `GET /api/records` | Todos | Ninguna | `{"items": [...]}` con los datos extraídos de las autorizaciones |
| `GET /api/records/export` | Todos | Ninguna | `datos_extraidos.xlsx` |
| `POST /api/extract` | Todos | `path` | Extrae los datos de un PDF y los guarda |
| `POST /api/certificates/import` | Todos | Ninguna | Importa todas las autorizaciones nuevas o modificadas en segundo plano. `202` |
| `GET /api/certificates/import/status` | Todos | Ninguna | Avance de la importación |

## 7. Entidades usuarias (carpeta 3)

| Método y ruta | Permiso | Entrada | Respuesta |
|---|---|---|---|
| `GET /api/entities` | Todos | `q`, `status`, `practice`, `license`, `department`, `locality`, `all`, `offset`, `limit` | Entidades con licencias y estado, paginadas |
| `GET /api/entity` | Todos | `name`, y opcionales `area`, `root`, `folder`, `folders_only`, `offset`, `limit` | Carpetas y documentos de la entidad |
| `GET /api/entity/licenses` | Todos | Ninguna | Licencias de operación extraídas |
| `GET /api/entity/preview` | Todos | `path` (relativa a `ENTITY_ROOT`) | El archivo para verlo en el navegador |
| `GET /api/entity/record` | Todos | `name` | Ficha de la entidad (RUT, domicilio, contacto, notas, equipos, `version`) e historial |
| `POST /api/entity/record` | Admin, Secretaría, Jefe Insp. | `name`, `version` y los campos `rut`, `address`, `city`, `department`, `phone`, `email`, `contact_details`, `notes` | Ficha actualizada. `409` si cambió la versión |
| `POST /api/entity/equipment` | Admin, Jefe Insp. | `name`, `action`, `item_ids` (filas de planificación) | Asocia o quita equipos de la entidad |
| `POST /api/entity/extract` | Todos | `path` | Extrae los datos de una licencia en PDF: `{"path", "license_number", "updated"}` |
| `POST /api/entity/import` | Todos | Ninguna | Importa las licencias nuevas o modificadas en segundo plano. `202` |
| `GET /api/entity/import/status` | Todos | Ninguna | Avance de la importación |
| `POST /api/entity/open-location`, `POST /api/entity/open-folder` | Todos | `path` | Abre el Explorador en el servidor. `202` |

## 8. Trámites (flujos de trabajo)

| Método y ruta | Permiso | Entrada | Respuesta |
|---|---|---|---|
| `GET /api/workflow` | Todos | Opcional `case_id` | Flujos, etapas, transiciones, usuarios, grupos y trámites visibles; con `case_id`, el detalle y el historial del trámite |
| `GET /api/workflow/export` | Todos | Ninguna | Excel con los trámites y su historial |
| `POST /api/workflow/cases` | Admin, Secretaría | `workflow_id`, `title`, `reference`, `description`, `request_type`, `linked_user_name` o `linked_entity_name`, `inspector_id`, `application_data` (objeto con los datos de la solicitud) | `201` con `{"id", "sent_to_chief", "sent_to_inspection"}` |
| `POST /api/workflow/cases/transition` | Etapa | `case_id`, `transition_id`, `comment`, opcional `inspector_id` | `{"saved": true}`. Mueve el trámite a la etapa siguiente o lo devuelve |
| `POST /api/workflow/cases/assignment` | Admin, Secretaría | `case_id`, `user_id` o `group_id` | `{"saved": true}` |
| `POST /api/workflow/cases/claim` | Miembro del grupo asignado con el rol de la etapa | `case_id` | `{"saved": true}`. Toma un trámite asignado al grupo |
| `POST /api/workflow/cases/deliver` | Admin, Secretaría | `case_id`, `delivery_method` (`presencial`, `apia` o `mail`) | `{"saved": true}`. Registra la entrega y finaliza |
| `POST /api/workflow/cases/link-folder` | Etapa (evaluación de Inspección) | `case_id`, `kind` (persona o entidad), `name` | `{"saved": true}` |
| `POST /api/workflow/users` | Admin | `username`, `display_name`, `password` (12 a 256), `role` (`admin`, `user` o un rol de flujo: `administracion`, `inspeccion`, `jefe_inspeccion`, `coordinacion`, `jefe_licenciamiento`, `abogado`, `director`) | `201` con la cuenta creada |
| `POST /api/workflow/groups` | Admin | `name`, `member_ids` | `201` con `{"id", "name"}` |
| `POST /api/workflow/definitions` | Admin | `name`, `description`, `stages` (lista) | `201` con `{"id", "name", "version"}` |
| `POST /api/workflow/transitions` | Admin | `workflow_id`, `from_stage_id`, `to_stage_id`, `label` | `{"saved": true}` |
| `POST /api/workflow/stage-assignment` | Admin | `stage_id`, `user_id` o `group_id` | `{"saved": true}`. Responsable por defecto de la etapa |
| `GET /api/workflow/accounts` | Admin | Ninguna | `{"accounts": [...]}`: todas las cuentas, activas e inactivas, con `id`, `username`, `display_name`, `role`, `workflow_role`, `active`, `created_at` y `pending` (trámites e inspecciones sin terminar asignados) |
| `POST /api/workflow/users/update` | Admin | `user_id` y al menos uno de `display_name`, `role` (mismos valores que al crear), `active` (`true`/`false`) | La cuenta actualizada con `pending`. Desactivar cierra sus sesiones. No se puede desactivar ni quitar el rol de administrador a la propia cuenta, y siempre debe quedar un administrador activo |
| `POST /api/workflow/users/password` | Admin | `user_id`, `password` (12 a 256) | `{"id", "reset": true}`. Reemplaza la contraseña de otra cuenta y cierra sus sesiones. Para la propia se usa `/api/account/password` |

Los cambios de cuentas y los restablecimientos de contraseña quedan registrados en `servidor.log` con quién los hizo. No hay borrado de cuentas: el historial de trámites e inspecciones las referencia.

## 9. Inspecciones

| Método y ruta | Permiso | Entrada | Respuesta |
|---|---|---|---|
| `GET /api/inspections` | Todos y Coordinación (cada rol ve lo suyo) | Ninguna | `{"current_user", "can_create", "calendar", "requirements", "inspectors", "inspections"}` |
| `GET /api/inspections/export` | Todos (exporta lo que el rol puede ver) | Ninguna | `inspecciones_historial.xlsx` |
| `POST /api/inspections` | Admin, Secretaría, Jefe Insp. (asignar inspectores o agendar desde la planificación: solo Admin y Jefe Insp.) | `application_date`, `case_number`, `company_name`, `rut`, `request_type`, `inspection_type`, `practice`, `equipment_model`, `contact_details`, `phone`, `address`, `city`, `email`, opcionales `entity_name`, `inspector_id`, `second_inspector_id`, `planning_item_id` | `201` con `{"id", "stage"}` |
| `POST /api/inspections/action` | Según la acción (tabla siguiente) | `inspection_id`, `version`, `action` y los campos de la acción | `{"id", "stage", "version"}`. `409` si cambió la versión |
| `POST /api/inspections/requirement` | Admin, Jefe Insp., Secretaría; el inspector, sobre los que cargó o los de su inspección | `requirement_id`, `action` (`resolve`, `extend` o `reopen`), `due_date` (para `extend`), `comment` | `{"id", "action"}` |

Acciones de `POST /api/inspections/action`:

| `action` | Etapa de origen → destino | Permiso | Campos adicionales |
|---|---|---|---|
| `assign` | `assignment` → `pre_inspection` | Admin, Jefe Insp. | `inspector_id`, opcional `second_inspector_id` |
| `save_checklist` | Sin cambio | Inspector asignado, Admin | `checklist` y datos de agenda |
| `complete_pre` | `pre_inspection` → `post_inspection` | Inspector asignado, Admin | `checklist`, `scheduled_date`, `scheduled_time`, `scheduled_place`, `locomotion`, horarios |
| `reschedule` | Sin cambio (antes de empezar el checklist posterior) | Inspector asignado, Admin | `scheduled_date`, `scheduled_time`, `scheduled_place` |
| `add_requirement`, `remove_requirement` | En `post_inspection` | Inspector asignado, Admin | `requirement_text`, `due_date` o `requirement_id` |
| `complete_post` | `post_inspection` → `chief_review` | Inspector asignado, Admin | `checklist`, `aris_not_applicable` |
| `return_post` | `chief_review` → `post_inspection` | Admin, Jefe Insp. | `comment` (obligatorio) |
| `approve` | `chief_review` → `send` | Admin, Jefe Insp. | Opcional `comment` |
| `send` | `send` → `completed` | Inspector asignado, Admin | `checklist`, `send_mail_saved`, `next_inspection_date` (actualiza la fila de planificación vinculada) |
| `set_second` | Sin cambio | Admin, Jefe Insp. | `second_inspector_id` |
| `set_entity` | Sin cambio | Admin, Secretaría, Jefe Insp. | `entity_name` |
| `coordinate_driver` | Sin cambio | Admin, Coordinación | `driver_name` |

## 10. Planificación (carpeta 5)

| Método y ruta | Permiso | Entrada | Respuesta |
|---|---|---|---|
| `GET /api/inspections/planning` | Admin, Jefe Insp. | Ninguna | Filas de planificación con estado de vencimiento, categorías y última sincronización |
| `GET /api/inspections/planning/export` | Admin, Jefe Insp. | Filtros de la vista | `planificacion_inspecciones.xlsx` |
| `POST /api/inspections/planning/sync` | Admin, Jefe Insp. | Ninguna | Relee las planillas de `PLANNING_ROOT` |
| `POST /api/inspections/planning/update` | Admin, Jefe Insp. | `id`, `version`, y `institution`, `practice`, `department`, `last_inspection`, `next_inspection`, `entity_name`, `notes`; o `restore: true` para volver a los valores de la planilla | Fila actualizada. `409` si cambió la versión |

## 11. Ejemplos de uso

Los ejemplos usan PowerShell desde el servidor contra la dirección interna. `$s` guarda la cookie de sesión.

**Iniciar sesión**

```powershell
$base = "http://127.0.0.1:8765"
$body = @{ username = "admin"; password = (Read-Host "Contraseña") } | ConvertTo-Json
Invoke-RestMethod "$base/api/login" -Method Post -ContentType "application/json" `
  -Body $body -SessionVariable s
```

Respuesta:

```json
{"user": {"id": 1, "username": "admin", "display_name": "Administrador", "role": "admin", "workflow_role": ""}}
```

**Consultar el estado (catálogo y respaldos)**

```powershell
Invoke-RestMethod "$base/api/status" -WebSession $s
```

**Buscar personas por cédula, de a 20**

```powershell
Invoke-RestMethod "$base/api/users?q=1234567&search_identity=1&limit=20" -WebSession $s
```

```json
{"items": [ ... ], "total": 1, "offset": 0, "limit": 20, "summary": { ... }, "warnings": [], "catalog": { ... }}
```

**Aprobar una inspección (Jefe de Inspección)**

```powershell
$body = @{ inspection_id = 42; version = 7; action = "approve" } | ConvertTo-Json
Invoke-RestMethod "$base/api/inspections/action" -Method Post -ContentType "application/json" `
  -Body $body -WebSession $s
```

```json
{"id": 42, "stage": "send", "version": 8}
```

Si otra persona la modificó antes, la respuesta es `409`:

```json
{"error": "La inspección cambió; actualiza e inténtalo nuevamente."}
```

**Descargar la exportación de inspecciones**

```powershell
Invoke-WebRequest "$base/api/inspections/export" -WebSession $s -OutFile inspecciones.xlsx
```

**Cerrar sesión**

```powershell
Invoke-RestMethod "$base/api/logout" -Method Post -WebSession $s
```
