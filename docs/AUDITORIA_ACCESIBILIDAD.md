# CarpetaZ: auditoría de accesibilidad (WCAG 2.2 nivel AA)

Fecha: 1 de diciembre de 2026. Alcance: todas las pantallas de la aplicación web (inicio de sesión, Mis Trámites, Mis Inspecciones y Planificación, Usuarios, Entidades usuarias, Datos extraídos, Configuración y panel de administración).

## Método

1. **Pruebas automáticas** con axe-core 4 (reglas WCAG 2.0, 2.1 y 2.2 A/AA y buenas prácticas) en Chrome, sobre 12 estados de pantalla. Se usó una copia aislada de la aplicación y de la base, que después se borró.
2. **Revisión del código** del frontend: `static/index.html`, `login.html`, las hojas de estilo y los 8 módulos de `static/js`.
3. **Pruebas manuales automatizadas:** recorrido con la tecla Tab, indicador de foco, reflujo a 320 px de ancho y texto al 200 %.

No incluye la prueba con lector de pantalla (NVDA o JAWS) ni la prueba con usuarios. Las debe hacer una persona antes de declarar conformidad.

## Resultado general

La base es buena:
- idioma declarado (`lang="es"`);
- regiones `header`, `nav` y `main`;
- todos los campos de formulario tienen etiqueta;
- los mensajes usan `role="status"`;
- los botones son botones reales;
- el visor ampliado de PDF usa `<dialog>` nativo, que gestiona el foco y la tecla Esc;
- los grupos de filtros usan `aria-pressed` y los paneles plegables, `aria-expanded`.

Aun así, **hoy no cumple AA**: hay 1 problema crítico, 5 importantes y varios menores, todos corregibles en el frontend sin tocar la lógica de trámites ni la base.

## Hallazgos

### Críticos (impiden usar una función)

| # | Criterio | Problema | Dónde |
|---|---|---|---|
| C1 | 2.1.1 Teclado | **La lista de trámites no se puede abrir con teclado.** Cada fila solo responde al clic del mouse y no tiene ningún botón o enlace enfocable. El recorrido con Tab salta de los filtros directo al panel de detalle. Quien no usa mouse no puede abrir un trámite. (En Inspecciones sí hay un botón dentro de la fila.) | `workflows.js` (`renderCases`) |

### Importantes

| # | Criterio | Problema | Dónde |
|---|---|---|---|
| I1 | 1.4.3 Contraste mínimo | El gris de textos secundarios (`#64748b`) no llega a 4,5:1 sobre los fondos grises y celestes: 4,39:1 sobre el fondo general, 4,26:1 en las listas y 4,22:1 en filas seleccionadas. Afecta subtítulos de sección, ayudas, paginación y los contadores de las listas (más de 600 elementos en Usuarios y Entidades). El texto de los paneles vacíos (`#94a3b8`) tiene 2,56:1. | `theme/tokens.css`, `styles.css` (`.empty-state`, `.user-list-count`, `.form-help`) |
| I2 | 1.4.11 Contraste no textual / 2.4.7 Foco visible | El indicador de foco de campos y listas desplegables es celeste claro (`#93c5fd`), con 1,9:1 sobre blanco (mínimo 3:1). Los botones usan el contorno por defecto del navegador, de 1 px, poco visible sobre botones de color. | `styles.css` (`input:focus…`), `login.css` |
| I3 | 4.1.2 Nombre, función, valor | Las pestañas principales (Mis Trámites, Mis Inspecciones, …) solo indican la pestaña activa con color. Un lector de pantalla no anuncia cuál está seleccionada. Falta `aria-current="page"` (o el patrón de pestañas ARIA). | `index.html`, `main.js` (`activateTab`) |
| I4 | 2.4.3 Orden del foco / 4.1.3 Mensajes de estado | Al abrir un trámite, una inspección o una ficha, el foco queda donde estaba y no se avisa que el panel de detalle cambió. Además, las fichas completas de usuario y entidad y el detalle de inspección están marcados como `aria-live`, así que el lector lee el panel entero cada vez que cambia. | `workflows.js`, `inspections.js`, `users.js`, `entities.js`, `index.html` |
| I5 | 4.1.3 Mensajes de estado | El estado del catálogo, arriba a la derecha, se actualiza cada 10 segundos dentro de un `role="status"`, así que el lector lo vuelve a anunciar periódicamente aunque no cambie nada importante. | `index.html`, `main.js` |
| I6 | 2.5.8 Tamaño del objetivo (nuevo en 2.2) | Los enlaces a documentos de la lista de licencias en Datos extraídos miden 19 px de alto, muy juntos (59 casos). Los botones pequeños de la lista de archivos de usuario miden 24 px de alto, justo en el límite. | `records.js`, `styles.css` |

### Menores

| # | Criterio | Problema |
|---|---|---|
| M1 | 1.3.1 / 2.4.6 Encabezados | Usuarios y Entidades no tienen título de sección (`h2`) y saltan de `h1` a `h3`. |
| M2 | 2.5.3 Etiqueta en el nombre | Los botones de meses de Planificación tienen un nombre accesible («enero de 2026: 3 vencimientos») que no empieza con el texto visible («enero 3»). Quien usa control por voz no puede activarlos diciendo lo que ve. |
| M3 | 1.3.1 | La tabla de equipos de entidad tiene una celda de encabezado vacía. Tres resúmenes y dos grupos de filtros tienen `aria-label` en un `div` sin rol, y ese nombre no se anuncia. |
| M4 | 3.3.1 / 3.3.3 Errores | Los errores de los formularios se muestran en un mensaje general, sin marcar el campo con `aria-invalid` ni asociarlo con `aria-describedby`. Las confirmaciones usan `window.confirm` (accesible, pero no se puede adaptar). |
| M5 | 1.4.10 Reflujo | A 320 px de ancho la página queda 40 px más ancha que la pantalla (botones de la lista de trámites). Las tablas de datos con desplazamiento propio están permitidas. |
| M6 | 2.4.1 Evitar bloques | No hay enlace «Saltar al contenido». Las regiones `header`, `nav` y `main` ya cubren el mínimo, pero AGESIC suele recomendar el enlace. |
| M7 | 2.2.1 Tiempo ajustable | La sesión vence a las 12 horas sin aviso previo. Es aceptable (más de 20 h es la excepción formal), pero conviene avisar antes de que venza para no perder lo que se está escribiendo. |

### Revisado sin problemas

- 1.1.1: no hay imágenes de contenido sin texto alternativo (los íconos están ocultos con `aria-hidden`).
- 1.3.5: los campos de usuario y contraseña tienen `autocomplete`.
- 2.4.2: hay título de página (desde la segunda revisión, además dice la sección activa).
- 3.1.1: el idioma está declarado.
- 2.3: no hay animaciones (solo transiciones de 0,12 s).
- 4.1.2: el diálogo del visor de PDF tiene nombre.
- 1.4.4: con el texto al 200 % no se pierde contenido.

## Plan de corrección propuesto

| Paso | Contenido | Esfuerzo |
|---|---|---|
| 1 | C1: botón «Abrir» (o el título como botón) en cada fila de trámite, igual que en Inspecciones | 1 h |
| 2 | I1 + I2: ajustar 3 o 4 colores en `tokens.css` (gris secundario a `#5b6678` o similar, foco de 3 px en azul oscuro para todos los controles) | 1 h |
| 3 | I3 + I4 + I5: `aria-current` en las pestañas, mover el foco al título del detalle al abrir un trámite, inspección o ficha, quitar `aria-live` de los paneles grandes y anunciar solo un texto corto; el estado del catálogo solo se anuncia al cambiar | 2–3 h |
| 4 | I6 + M1–M6: tamaño de enlaces, encabezados, nombres de los meses, encabezado vacío, `role="group"`, errores por campo, reflujo, enlace de salto | 3–4 h |
| 5 | Pruebas automáticas nuevas (axe en las pantallas principales y teclado en la lista de trámites) para que no vuelva a pasar | 1–2 h |
| 6 | Volver a auditar y escribir la declaración de accesibilidad | 1 h |

Total estimado: **1,5 a 2 días de trabajo**. Ninguno de estos cambios modifica la lógica de trámites, inspecciones ni la base de datos: solo HTML, CSS y JavaScript de la interfaz. Algunos cambian levemente cómo se ven las pantallas (grises un poco más oscuros, borde de foco más marcado).

Después de las correcciones conviene una prueba con NVDA (gratuito) y teclado por una persona del equipo, y, si AGESIC lo pide, su revisión formal.

## Estado tras las correcciones (1 de diciembre de 2026)

**Nueva auditoría con axe sobre las mismas 12 pantallas: 0 incumplimientos** (antes: 5 reglas incumplidas, con unos 700 casos contando las repeticiones entre pantallas). Quedan 6 avisos «a revisar manualmente»: 4 en las flechas ‹ › del calendario, que tienen nombre «Mes anterior» y «Mes siguiente», y 2 de contraste en contadores de un solo carácter. Ninguno es un incumplimiento.

| # | Estado | Qué se hizo |
|---|---|---|
| C1 | Corregido | Cada fila de trámite tiene un botón con el nombre del trámite (`aria-pressed` indica el seleccionado). Probado: Tab hasta el botón, Enter abre el trámite y el foco pasa al título del detalle. |
| I1 | Corregido | Gris secundario `#556275` (5,5:1 o más sobre todos los fondos), también en los paneles vacíos. Se reemplazaron los grises fijos de `styles.css` por el token. |
| I2 | Corregido | Foco de 3 px en `#1d4ed8` (6,7:1) para todos los controles, también en el inicio de sesión. El borde del día actual del calendario pasó a `#3b82f6` (3,7:1). |
| I3 | Corregido | La pestaña activa (y Configuración) llevan `aria-current="page"`; la carpeta o institución abierta, `aria-current="true"`. |
| I4 | Corregido | Al abrir un trámite, una inspección o una ficha de usuario o entidad, el foco va al título del detalle. Se quitó `aria-live` de los paneles grandes; el aviso corto («Ficha de … cargada») sigue en el mensaje de estado. |
| I5 | Corregido | El estado del catálogo se sigue viendo, pero ya no se anuncia cada 10 segundos. |
| I6 | Corregido | Los enlaces a documentos de licencias van uno por renglón con 24 px de alto; los botones pequeños de la lista de archivos pasaron a 28 px. |
| M1 | Corregido | Usuarios y Entidades tienen un `h2` (solo para lectores de pantalla, para no cambiar el diseño). |
| M2 | Corregido | Los botones de meses muestran «enero 3» y su nombre accesible es «enero 3 vencimientos en 2026». |
| M3 | Corregido | Las columnas sin título tienen un título oculto («Asociar», «Acciones»); los grupos con nombre tienen `role="group"`. |
| M4 | Parcial | Los campos obligatorios usan la validación del navegador, que marca el campo y lo anuncia. Los errores que detecta la interfaz (confirmación de contraseña, reasignación sin persona, motivo de observación o rechazo vacío, firma digital sin indicar, requerimiento sin texto o plazo, plazo no posterior) marcan el campo con `aria-invalid`, lo asocian al mensaje con `aria-describedby`, le dan un borde rojo y le pasan el foco (`markInvalid` en `common.js`). Falta asociar cada error del servidor a su campo (requiere que el servidor devuelva el campo con error). |
| M5 | Corregido | La página ya no se desborda a 320 px (el ancho mínimo era 360 px). Las tablas anchas conservan su desplazamiento propio, que WCAG permite. |
| M6 | Corregido | Enlace «Saltar al contenido», visible al recibir el foco. |
| M7 | Pendiente | Aviso antes de que venza la sesión de 12 horas. Se puede agregar más adelante; figura como excepción en la declaración de accesibilidad. |

Además, con «reducir movimiento» activado en el sistema se desactivan las transiciones.

**Pruebas:** `tests/test_accessibility.mjs` (11 pruebas) controla que no vuelvan atrás el contraste de los tokens, el foco, el enlace de salto, el idioma, los títulos h2, los roles, los paneles sin `aria-live`, el botón de cada trámite, el foco al detalle y `aria-current`. Se ejecuta con las demás pruebas de la interfaz: `node --test tests/test_accessibility.mjs` (o todas las `.mjs`).

**Falta para declarar conformidad:** prueba con lector de pantalla (NVDA) y teclado por una persona, sobre los flujos principales: iniciar sesión, crear y avanzar un trámite, completar una inspección y buscar un usuario o una entidad.

## Segunda revisión (1 de diciembre de 2026)

Detalles que quedaban después de la primera corrección:

| Criterio | Qué se hizo |
|---|---|
| Declaración | Sección «Accesibilidad» en ⚙ Configuración y `docs/DECLARACION_ACCESIBILIDAD.md` (WCAG 2.2 AA, Decreto 406/022, estado «parcialmente conforme», excepciones, fecha, método y contacto), enlazada desde el README. |
| 3.3.1 Identificación de errores | Ver M4: los errores de validación de la interfaz quedan asociados a su campo. |
| 1.4.3 Contraste | El contador de la pestaña de filtro seleccionada tenía blanco sobre un fondo blanco al 22 % sobre `#1d4ed8` (4,24:1). Ahora el fondo es al 12 % (5,25:1) con un borde interior blanco para que se siga viendo la pastilla. |
| 2.4.7 Foco visible | Los campos de fecha y hora muestran el contorno de foco aunque el foco esté en sus segmentos internos (`:focus-within`). La vista previa PDF muestra el contorno cuando el foco entra en el documento (`frame-focused`, desde `main.js`). |
| 2.4.2 Titulado de páginas | El título de la ventana dice la sección activa: «Mis Trámites · CarpetaZ», «Configuración · CarpetaZ», etc. |
| 2.5.3 Etiqueta en el nombre | Las flechas del calendario ya no tienen un `aria-label` distinto de lo que se ve: el símbolo ‹ › está oculto para el lector y el nombre «Mes anterior» / «Mes siguiente» es texto oculto visualmente. Esto también elimina los 4 avisos de axe de la primera revisión. |
| 4.1.2 | Los grupos de filtros y resúmenes ya tenían `role="group"` desde la primera corrección. |
| Objetivos | Casillas y botones de opción de 18 × 18 px con el color principal. |

**Nueva pasada de axe** sobre las mismas 12 pantallas (copia aislada de la aplicación y de la base, borrada después): **0 incumplimientos** y 1 aviso «a revisar» (axe no pudo calcular el fondo de un título del historial de una inspección por un pseudoelemento; a simple vista el contraste es correcto). Se comprobó además en el navegador: el título de la ventana por sección, la declaración en Configuración, `aria-invalid` + `aria-describedby` + foco + borde rojo en la confirmación de contraseña, el contorno de foco de 3 px en un campo de fecha, casillas de 18 px, el recorrido con teclado de Mis Trámites y el reflujo a 320 px. El contorno de la vista previa PDF se revisó en el código; conviene confirmarlo a mano en Chrome con Tab hasta el visor.

**Pruebas:** `tests/test_accessibility.mjs` suma controles para la declaración, la asociación de errores, el título por sección y las flechas del calendario.
