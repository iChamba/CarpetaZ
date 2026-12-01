# Declaración de accesibilidad de CarpetaZ

## Compromiso

CarpetaZ busca que su aplicación web pueda usarla cualquier persona, también quien usa solo el teclado, un lector de pantalla, ampliación de pantalla o control por voz.

## Norma aplicable

- **Pautas de Accesibilidad para el Contenido Web (WCAG) 2.2, nivel AA**, del W3C.
- **Decreto 406/022** (Uruguay), sobre accesibilidad de los contenidos digitales del Estado, y los lineamientos técnicos de AGESIC que lo acompañan.

## Estado de conformidad

CarpetaZ es **parcialmente conforme** con WCAG 2.2 nivel AA: cumple la mayoría de los criterios, con las excepciones que se detallan abajo.

Se puede usar completa con teclado y con lector de pantalla: inicio de sesión, Mis Trámites, Mis Inspecciones y Planificación, Usuarios, Entidades usuarias, Datos extraídos y Configuración.

## Contenido que no cumple

| Qué | Criterio | Motivo |
|---|---|---|
| Documentos PDF de la vista previa | Varios (1.1.1, 1.3.1, 2.4.2, entre otros) | Son los archivos originales de cada carpeta, generados por terceros (entidades usuarias y otras áreas). CarpetaZ los muestra tal cual y su accesibilidad depende de quien los generó. |
| Vencimiento de la sesión | 2.2.1 Tiempo ajustable | La sesión vence a las 12 horas sin aviso previo, así que se puede perder lo que se esté escribiendo en ese momento. Está previsto agregar un aviso antes del vencimiento. |

## Fecha y método de evaluación

- **Fecha:** 1 de diciembre de 2026.
- **Método:** autoevaluación con axe-core (reglas WCAG 2.0, 2.1 y 2.2 A y AA) sobre las pantallas principales, más revisión manual del recorrido con teclado, del indicador de foco, del reflujo a 320 px y del texto al 200 %.
- **Detalle:** [AUDITORIA_ACCESIBILIDAD.md](AUDITORIA_ACCESIBILIDAD.md).
- Falta la prueba con lector de pantalla (NVDA) hecha por una persona sobre los flujos principales.

## Contacto

Si encuentras una barrera de accesibilidad, avisa al administrador de CarpetaZ indicando la pantalla y lo que intentabas hacer.

- Responsable: [completar]
- Correo: [completar]
- Plazo de respuesta: [completar]
