// Controles de accesibilidad (WCAG 2.2 AA) que no deben volver atrás.
// Ver docs/AUDITORIA_ACCESIBILIDAD.md para el detalle de cada criterio.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const read = path => readFileSync(new URL(`../static/${path}`, import.meta.url), "utf8");
const html = read("index.html");
const login = read("login.html");
const tokens = read("theme/tokens.css");
const styles = read("styles.css");
const loginCss = read("login.css");
const workflows = read("js/workflows.js");
const main = read("js/main.js");

function luminance(hex) {
  const value = hex.replace("#", "");
  const full = value.length === 3 ? [...value].map(c => c + c).join("") : value;
  const [r, g, b] = [0, 2, 4].map(i => parseInt(full.slice(i, i + 2), 16) / 255)
    .map(c => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a, b) {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

function token(name) {
  const match = tokens.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{3,6})`));
  assert.ok(match, `falta el token --${name}`);
  return match[1];
}

// Fondos sobre los que aparece el texto secundario (general, tarjetas, listas, filas seleccionadas).
const BACKGROUNDS = ["#ffffff", "#f3f6fb", "#f8fafc", "#f1f5f9", "#edf3fa", "#eaf2ff", "#eff6ff"];

test("1.4.3: el texto secundario tiene contraste de 4,5:1 sobre todos los fondos", () => {
  const muted = token("color-text-muted");
  for (const background of BACKGROUNDS) {
    const ratio = contrast(muted, background);
    assert.ok(ratio >= 4.5, `${muted} sobre ${background}: ${ratio.toFixed(2)}:1`);
  }
});

test("1.4.3: no quedan grises de texto por debajo del mínimo", () => {
  assert.doesNotMatch(styles, /(?<![-\w])color:\s*#(64748b|94a3b8)/i);
  assert.doesNotMatch(loginCss, /(?<![-\w])color:\s*#(64748b|94a3b8)/i);
});

test("1.4.11 y 2.4.7: el foco es visible y contrasta 3:1", () => {
  const focus = token("color-focus");
  assert.ok(contrast(focus, "#ffffff") >= 3);
  assert.ok(contrast(focus, "#f3f6fb") >= 3);
  assert.match(styles, /:focus-visible \{ outline: 3px solid var\(--color-focus\)/);
  assert.doesNotMatch(styles + loginCss, /#93c5fd/i, "el celeste claro no alcanza 3:1");
});

test("2.4.1: hay un enlace para saltar al contenido", () => {
  assert.match(html, /<a class="skip-link" href="#contenido">Saltar al contenido<\/a>/);
  assert.match(html, /<main id="contenido" tabindex="-1">/);
});

test("3.1.1: el idioma de las páginas está declarado", () => {
  assert.match(html, /<html lang="es">/);
  assert.match(login, /<html lang="es">/);
});

test("1.3.1: cada sección principal tiene un título h2", () => {
  const panes = [...html.matchAll(/<section class="pane[^"]*" id="(pane-[\w-]+)"/g)].map(m => m[1]);
  assert.ok(panes.length >= 6);
  for (const pane of panes) {
    const start = html.indexOf(`id="${pane}"`);
    const next = html.indexOf('<section class="pane', start + 1);
    const body = html.slice(start, next === -1 ? undefined : next);
    assert.match(body, /<h2[\s>]/, `${pane} no tiene h2`);
  }
});

test("4.1.2: los div con nombre accesible tienen un rol", () => {
  for (const [tag] of html.matchAll(/<div\b[^>]*aria-label=[^>]*>/g)) {
    assert.match(tag, /\brole="/, tag);
  }
});

test("4.1.3: los paneles grandes no se leen enteros en cada cambio", () => {
  for (const id of ["inspection-detail", "user-profile", "entity-profile", "workflow-case-detail"]) {
    const tag = html.match(new RegExp(`<section id="${id}"[^>]*>`))[0];
    assert.doesNotMatch(tag, /aria-live/, id);
  }
  // El estado del catálogo cambia cada pocos segundos: se muestra, pero no se anuncia.
  assert.doesNotMatch(html.match(/<div[^>]*id="catalog-status"[^>]*>/)[0], /role="status"/);
});

test("2.1.1: cada trámite de la lista se abre con un botón (teclado)", () => {
  const render = workflows.slice(workflows.indexOf("function renderCases"));
  assert.match(render, /element\("button", item\.workflow_name, "inspection-row-title workflow-row-title"\)/);
  assert.match(render, /open\.type = "button"/);
  assert.match(render, /aria-pressed/);
});

test("2.4.3: al abrir un trámite el foco pasa al detalle", () => {
  assert.match(workflows, /selectCase\(item\.id, true\)/);
  assert.match(workflows, /if \(moveFocus\) focusDetailHeading\(byId\("workflow-case-detail"\)\)/);
});

test("4.1.2: la pestaña activa se anuncia con aria-current", () => {
  assert.match(main, /tab\.setAttribute\("aria-current", "page"\)/);
});

const common = read("js/common.js");
const inspections = read("js/inspections.js");

test("Declaración de accesibilidad en Configuración y en docs", () => {
  const settings = html.slice(html.indexOf('id="pane-settings"'), html.indexOf('id="pane-inspections"'));
  assert.match(settings, /class="[^"]*accessibility-statement" aria-labelledby="accessibility-title"/);
  assert.match(settings, /<h3 id="accessibility-title">Accesibilidad<\/h3>/);
  assert.match(settings, /WCAG\) 2\.2 nivel AA/);
  assert.match(settings, /<strong>parcialmente conforme<\/strong>/);
  const statement = readFileSync(new URL("../docs/DECLARACION_ACCESIBILIDAD.md", import.meta.url), "utf8");
  assert.match(statement, /406\/022/);
  assert.match(statement, /parcialmente conforme/i);
  const readme = readFileSync(new URL("../README.md", import.meta.url), "utf8");
  assert.match(readme, /docs\/DECLARACION_ACCESIBILIDAD\.md/);
});

test("3.3.1: los errores de validación quedan asociados a su campo", () => {
  assert.match(common, /export function markInvalid\(field, messageId\)/);
  assert.match(common, /setAttribute\("aria-invalid", "true"\)/);
  assert.match(common, /setAttribute\("aria-describedby", messageId\)/);
  assert.match(main, /markInvalid\(form\.elements\.confirm_password, "password-message"\)/);
  assert.match(workflows, /markInvalid\(assignmentSelect, "workflow-message"\)/);
  assert.equal(workflows.match(/markInvalid\(comment, "workflow-message"\)/g)?.length, 2);
  assert.doesNotMatch(workflows, /comment\.focus\(\)/);
  assert.match(workflows, /markInvalid\(applicationFields\.querySelector\('\[name="digital_signature"\]'\), "workflow-message"\)/);
  assert.match(inspections, /if \(!due\.value\) markInvalid\(due, "inspection-message"\)/);
  assert.match(inspections, /if \(!text\.value\.trim\(\)\) markInvalid\(text, "inspection-message"\)/);
  assert.match(inspections, /"Elige un plazo posterior al actual\.", "error"\);\s*markInvalid\(due, "inspection-message"\)/);
  assert.match(styles, /\[aria-invalid="true"\] \{ border-color: var\(--color-danger\) !important; \}/);
});

test("2.4.2: el título de la página dice la sección activa", () => {
  const activate = main.slice(main.indexOf("function activateTab"), main.indexOf("function loadTabOnce"));
  assert.match(activate, /name === "settings" \? "Configuración" : activeTab\?\.textContent\.trim\(\)/);
  assert.match(activate, /document\.title = `\$\{section\} · CarpetaZ`/);
});

test("2.5.3: las flechas del calendario no usan un aria-label distinto del texto", () => {
  for (const [id, name] of [["inspection-prev-month", "Mes anterior"], ["inspection-next-month", "Mes siguiente"]]) {
    const button = html.match(new RegExp(`<button[^>]*id="${id}"[^>]*>.*?</button>`))?.[0];
    assert.ok(button, id);
    assert.doesNotMatch(button, /aria-label/);
    assert.match(button, new RegExp(`<span class="visually-hidden">${name}</span>`));
  }
});
