# CarpetaZ: documento de arquitectura de la solución

Responde a los puntos 4.1 (Arquitectura), 4.6 (Documentación) y 5 (Documento de arquitectura: diseño, componentes, interfaces, modelo de datos, estrategia de integración) de los *Lineamientos Técnicos para Soluciones Informáticas Contratadas* v1.2 del MIEM.

Describe la versión publicada en la rama `main` el 27 de noviembre de 2026, que es la que corre en la PC de Manuel. Documentos relacionados: [INVENTARIO_COMPONENTES.md](INVENTARIO_COMPONENTES.md), [API.md](API.md), [esquema_base_de_datos.sql](esquema_base_de_datos.sql), [configuracion_ejemplo.env](configuracion_ejemplo.env), la Guía de seguridad, la Guía de datos y respaldos, la Guía de usuario y la Solicitud a IT.

## 1. Propósito y alcance

CarpetaZ es una aplicación web interna del área de Licenciamiento e Inspecciones (ARNR). Se usa para:

- consultar los documentos de las carpetas compartidas de CARPETA Z URUGUAY (autorizaciones individuales, entidades usuarias y planillas), sin modificarlos;
- extraer datos de autorizaciones individuales y licencias de operación en PDF;
- gestionar los trámites de autorización y licencia mediante flujos con etapas, asignaciones e historial;
- gestionar inspecciones (asignación, checklists, agenda, chofer, requerimientos y envío) y la planificación de próximas inspecciones;
- exportar datos a Excel.

La usan solo funcionarios del MIEM, desde la red interna. No tiene usuarios externos ni ciudadanos.

## 2. Vista general

```mermaid
flowchart LR
  subgraph Clientes["PC de los funcionarios"]
    B[Navegador]
  end
  subgraph Servidor["Servidor Windows interno"]
    P[Proxy inverso HTTPS<br/>IIS ARR / nginx]
    subgraph App["Proceso Python: CarpetaZ"]
      H[server.py<br/>HTTP + sesión + despacho]
      R[routes/*<br/>API por módulo]
      L[Lógica de dominio<br/>documents, extraction,<br/>catalog, inspection_planning]
      T[Hilos en segundo plano<br/>catálogo, actualización,<br/>importaciones, respaldos]
    end
    DB[(SQLite<br/>APP_DATA_DIR/documentos.sqlite3)]
    LOG[[servidor.log]]
    BK[(BACKUP_DIR<br/>respaldos verificados)]
    W[Microsoft Word COM<br/>opcional]
  end
  FS[(Carpetas compartidas SMB<br/>3 Entidades, 4 Autorizaciones,<br/>5 Planillas)]
  B -- HTTPS 443 --> P -- HTTP 127.0.0.1:8765 --> H
  H --> R --> L
  R --> DB
  T --> DB
  T --> BK
  L -- solo lectura --> FS
  L -.-> W
  H --> LOG
```

Es un **único proceso** (monolito modular). El servidor HTTP es `ThreadingHTTPServer` de la biblioteca estándar, que atiende cada petición en un hilo. No tiene TLS propio: el HTTPS lo pone el proxy inverso.

## 3. Capas y módulos

| Capa | Módulos | Responsabilidad |
|---|---|---|
| Presentación | `static/index.html`, `static/login.html`, `static/styles.css`, `static/theme/tokens.css`, `static/js/*.js` | Interfaz de una sola página en JavaScript sin frameworks. Consume la API JSON. Un módulo JS por área: `documents`, `users`, `entities`, `records`, `workflows`, `inspections`, más `common` y `main` |
| Transporte y sesión | `server.py`, `auth.py` | Recibe las peticiones, valida la sesión, aplica el bloqueo del rol Coordinación, despacha a las rutas, sirve los archivos estáticos con cabeceras de seguridad y convierte los errores en respuestas JSON sin detalles técnicos |
| API (controladores) | `routes/documents.py`, `routes/users.py`, `routes/entities.py`, `routes/entity_profiles.py`, `routes/records.py`, `routes/workflows.py`, `routes/inspections.py`, `routes/planning.py` | Una clase *mixin* por área que se combina en `RequestHandler`. Validan la entrada, comprueban permisos por rol y ejecutan las operaciones |
| Dominio | `documents.py`, `extraction.py`, `catalog.py`, `inspection_planning.py` | Lectura de archivos y rutas seguras, extracción de datos de PDF y Word, catálogo de archivos, lectura de planillas de planificación. No dependen de HTTP |
| Infraestructura | `settings.py`, `database.py`, `backup.py`, `auto_refresh.py` | Configuración por variables de entorno, conexión y esquema SQLite, respaldos programados y actualización periódica |
| Arranque | `app.py`, `setup.bat`, `start_local.bat`, `start_lan.bat` | Punto de entrada, instalación del entorno y arranque en modo prueba o red |

**Limitación conocida.** En los módulos de `routes/` la lógica de negocio y el SQL están junto al manejo de la petición (por ejemplo `routes/workflows.py` tiene unas 1.500 líneas). La separación entre presentación, negocio e infraestructura que piden los lineamientos (4.1) se cumple entre la interfaz y el servidor, y para la lógica de documentos, pero no dentro de los controladores. Separar una capa de servicios es una mejora posible si el sistema sigue creciendo.

## 4. Procesos en segundo plano

| Hilo | Módulo | Cuándo corre | Qué hace |
|---|---|---|---|
| Catálogo | `documents.start_catalog` → `catalog.sync_file_catalog` | Al arrancar y con **Actualizar catálogo** | Recorre `DOCUMENT_ROOT` y `ENTITY_ROOT` y registra nombre, tamaño y fecha de cada archivo compatible |
| Actualización automática | `auto_refresh.py` | Cada `AUTO_REFRESH_MINUTES` (15) desde que termina la anterior | Vuelve a recorrer las carpetas y procesa solo los archivos nuevos o modificados |
| Importación de certificados | `routes/records.py` | Bajo demanda y en la actualización automática | Extrae datos de las autorizaciones individuales en PDF |
| Importación de licencias | `routes/entities.py` | Bajo demanda y en la actualización automática | Extrae datos de las licencias de operación de las entidades |
| Respaldos | `backup.py` | Al arrancar si el último tiene más de `BACKUP_INTERVAL_HOURS`, y luego cada hora revisa | Respaldo con la API de SQLite, verificación de integridad y rotación |

Todos son hilos *daemon* del mismo proceso. Se coordinan con bloqueos en memoria (`INDEX_LOCK`, `INDEX_STATE_LOCK`), así que **solo puede correr una instancia de la aplicación sobre la misma base**.

## 5. Modelo de datos

La base es un único archivo SQLite en `APP_DATA_DIR` (modo WAL). Tiene 27 tablas y el esquema completo está en [esquema_base_de_datos.sql](esquema_base_de_datos.sql). La aplicación lo crea y lo migra sola al arrancar (`database.initialize_db`): agrega tablas y columnas sin borrar datos.

```mermaid
erDiagram
  workflow_users ||--o{ workflow_sessions : "tiene"
  workflow_users }o--o{ workflow_groups : "workflow_group_members"
  workflow_definitions ||--o{ workflow_stages : "etapas"
  workflow_definitions ||--o{ workflow_transitions : "transiciones"
  workflow_definitions ||--o{ workflow_cases : "trámites"
  workflow_cases ||--o| workflow_case_application_data : "datos de solicitud individual"
  workflow_cases ||--o| workflow_case_entity_data : "datos de solicitud de entidad"
  workflow_cases ||--o{ workflow_case_stage_assignments : "asignación por etapa"
  workflow_cases ||--o{ workflow_events : "historial"
  workflow_users ||--o{ inspections : "inspector, segundo, creador"
  inspections ||--o{ inspection_events : "historial"
  inspections ||--o{ inspection_requirements : "requerimientos"
  planning_items ||--o{ inspections : "agendada desde"
  planning_items ||--o{ planning_events : "historial"
  entity_profiles ||--o{ entity_profile_events : "historial"
```

| Grupo | Tablas | Contenido |
|---|---|---|
| Cuentas y sesiones | `workflow_users`, `workflow_sessions`, `workflow_groups`, `workflow_group_members` | Cuentas con hash PBKDF2 de la contraseña, rol y rol de flujo; sesiones guardadas como SHA-256 del token; grupos |
| Trámites | `workflow_definitions`, `workflow_stages`, `workflow_transitions`, `workflow_entity_types`, `workflow_cases`, `workflow_case_application_data`, `workflow_case_entity_data`, `workflow_case_stage_assignments`, `workflow_events` | Cinco flujos predefinidos (Autorización Individual, Autorización de transporte, Comercialización y servicio, Licencia de Construcción, Licencia de Operación) con 36 etapas; trámites, datos de solicitud, asignaciones e historial con duración por etapa |
| Inspecciones | `inspections`, `inspection_events`, `inspection_requirements` | Inspección con etapa (`assignment` → `pre_inspection` → `post_inspection` → `chief_review` → `send` → `completed`), checklists, agenda, locomoción y chofer; historial y requerimientos con plazo |
| Planificación | `planning_items`, `planning_events`, `planning_sync` | Filas leídas de las planillas de la carpeta 5, con correcciones manuales separadas de los valores leídos (`sheet_*` y `manual_*`) e historial |
| Entidades | `entity_profiles`, `entity_profile_events` | Ficha de cada entidad usuaria (RUT, dirección, contacto) e historial |
| Datos extraídos | `extracted_records`, `entity_licenses`, `certificate_import_cache`, `entity_license_import_cache` | Datos leídos de autorizaciones y licencias, con caché por tamaño y fecha para no releer |
| Catálogo | `file_catalog`, `file_catalog_state` | Inventario de archivos de las carpetas. Se reconstruye solo si se pierde |

**Control de concurrencia.** Las tablas que se editan desde varias pantallas (`inspections`, `planning_items`, `entity_profiles`) tienen una columna `version`. Cada cambio debe enviar la versión que leyó y se rechaza si otro usuario la modificó antes (bloqueo optimista).

**Datos personales.** La base guarda nombres, cédulas, correos y teléfonos de personas autorizadas y de contactos de entidades. Hay que tratarla, igual que sus respaldos, como información con datos personales (Ley 18.331).

## 6. Seguridad (resumen)

El detalle está en la Guía de seguridad. En resumen:

- autenticación con cuentas propias, contraseñas PBKDF2-HMAC-SHA256 con 310.000 iteraciones y bloqueo tras 5 intentos fallidos;
- sesión por cookie `HttpOnly`, `SameSite=Strict`, de 12 horas, y `Secure` con `SESSION_COOKIE_SECURE=1`;
- permisos por rol comprobados en el servidor;
- las rutas de archivos pedidas se validan para que no salgan de la carpeta raíz (`documents.safe_relative_path`);
- cabeceras `Content-Security-Policy`, `X-Content-Type-Options` y `Referrer-Policy`;
- las exportaciones a Excel guardan los valores como texto para evitar inyección de fórmulas.

Los requisitos de seguridad institucionales (punto 4.12 de los lineamientos) están en otro documento del MIEM, que todavía hay que revisar.

## 7. Estrategia de integración

- **Hacia los usuarios:** API JSON propia sobre HTTP, publicada por HTTPS mediante el proxy. Está documentada en [API.md](API.md).
- **Hacia los documentos:** acceso de solo lectura al sistema de archivos (rutas locales o UNC). No hay integración con gestores documentales.
- **Hacia otros sistemas:** ninguna. No consume servicios de la Plataforma de Interoperabilidad (PDI) ni APIs del MIEM, y no expone servicios para terceros.
- **Identidad:** cuentas propias, porque solo la usan funcionarios internos. No integra Active Directory, ID Uruguay ni SCIM. El administrador gestiona altas, bajas, cambios de rol y contraseñas desde **Mis Trámites › Administración de usuarios y flujos › Cuentas**.

## 8. Decisiones de arquitectura

| # | Decisión | Motivo | Consecuencia |
|---|---|---|---|
| D1 | Python con biblioteca estándar y solo 3 dependencias | Simplicidad de instalación y mantenimiento en una PC o servidor Windows sin otras plataformas | `http.server` no es un servidor de producción: se exige un proxy HTTPS delante |
| D2 | SQLite en modo WAL | No hace falta un motor de base aparte; el volumen es chico (unos 64 MB) | Una sola instancia por base. La base debe estar en disco local, nunca en SMB |
| D3 | Los documentos originales solo se leen | Las carpetas compartidas son la fuente oficial y tienen su propio respaldo | La aplicación nunca mueve, edita ni borra documentos. Lo que se carga en ella vive solo en su base |
| D4 | Configuración por variables de entorno | Separar configuración y secretos del código; mismo código en prueba y producción | No hay archivo de configuración; ver [configuracion_ejemplo.env](configuracion_ejemplo.env) |
| D5 | Esquema migrado por código al arrancar | Actualizar sin pasos manuales de base de datos | Antes de cada actualización hay que respaldar (Guía de datos §6) |
| D6 | Cuentas propias en lugar de AD o ID Uruguay | Usuarios internos y pocos; no había integración disponible | Altas, bajas, cambios de rol y restablecimiento de contraseñas desde la pantalla Cuentas (solo administradores). No hay SCIM ni integración con el directorio: es la principal deuda frente al punto 4.7 |
| D7 | Interfaz sin frameworks ni CDN | Sin dependencias de terceros en el navegador y una CSP estricta | El mantenimiento de la interfaz es manual |
| D8 | Lectura de `.doc` mediante Word por COM | Hay documentos antiguos en ese formato | Requiere Word en el servidor; Microsoft no lo recomienda en servicios. Decisión pendiente de IT |

## 9. Calidad y pruebas

- 16 archivos de pruebas en `tests/`: 10 de Python (`unittest`), entre ellos `test_security.py`, `test_backup.py` y `test_performance.py`, y 6 de JavaScript (`.mjs`, con Node.js), entre ellos `test_accessibility.mjs` (controles de WCAG 2.2 AA).
- Ejecución: `.venv\Scripts\python.exe -m unittest discover -s tests -v` (206 pruebas de Python al 1/12/2026).
- Revisión estática con `ruff` (`pyproject.toml`): reglas E, W, F y B, sin observaciones pendientes.
- Los errores inesperados se registran con su traza en `appdata/servidor.log` (rotación de 1 MB, 3 archivos) y el usuario recibe un mensaje genérico.
- Las acciones de negocio quedan en tablas de historial (`workflow_events`, `inspection_events`, `planning_events`, `entity_profile_events`). Las peticiones HTTP normales no se registran: el registro de accesos lo lleva el proxy.
