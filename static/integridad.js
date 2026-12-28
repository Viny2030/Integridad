/* integridad. — una sola pagina que consume /api/*.
   Cada seccion se carga recien cuando se abre, con estados de carga, vacio y
   error. Todo texto que viene de los datos pasa por esc(). */
"use strict";

const INDICADORES = {
  ind_tipo_procedimiento: { n: 3, corto: "Tipo", nombre: "Procedimiento no abierto" },
  ind_plazo_publicacion: { n: 4, corto: "Publ.", nombre: "Plazo de publicación" },
  ind_plazo_decision: { n: 5, corto: "Decis.", nombre: "Plazo de decisión" },
  ind_benford: { n: 7, corto: "Benf.", nombre: "Ley de Benford" },
  ind_participacion_proveedor: { n: 8, corto: "Part.", nombre: "Participación del proveedor en el gasto del comprador",
    etiqueta: "Participación del proveedor" },
  ind_mercados_distintos: { n: 9, corto: "Merc.", nombre: "Mercados distintos" },
};
const TODOS_D22 = [
  [1, "Un solo oferente"], [2, "Convocatoria publicada"], [3, "Procedimiento no abierto"],
  [4, "Plazo de publicación"], [5, "Plazo de decisión"], [6, "Proveedor en guarida fiscal"],
  [7, "Ley de Benford"], [8, "Participación del proveedor en el gasto del comprador"],
  [9, "Mercados distintos"], [10, "Requisitos a medida (NLP)"], [11, "Exclusión de todas las ofertas menos una"],
];
const D22_EN = ["Single bidder", "Call for tender published", "Non-open procedure", "Advertisement period",
  "Decision period", "Supplier in a tax haven", "Benford's law", "Supplier share of the buyer's spending",
  "Distinct markets", "Tailored requirements (NLP)", "All bids but one excluded"];
const COLORES = { cyan: "#0891b2", azul: "#2563eb", rojo: "#dc2626", ambar: "#d97706", verde: "#059669",
  texto: "#475569", grilla: "#e2e8f0" };
const INDICADORES_EN = {
  ind_tipo_procedimiento: "Non-open procedure",
  ind_plazo_publicacion: "Advertisement period",
  ind_plazo_decision: "Decision period",
  ind_benford: "Benford's law",
  ind_participacion_proveedor: "Supplier share of spending",
  ind_mercados_distintos: "Distinct markets",
};

const CORTOS_EN = { ind_tipo_procedimiento: "Type", ind_plazo_publicacion: "Advt.", ind_plazo_decision: "Decis.",
  ind_benford: "Benf.", ind_participacion_proveedor: "Share", ind_mercados_distintos: "Mkts." };

// idioma de todo el sitio
let idiomaActual = "es";
const T = (es, en) => (idiomaActual === "en" ? en : es);
const nomInd = (k) => T(INDICADORES[k]?.etiqueta || INDICADORES[k]?.nombre || k, INDICADORES_EN[k] || k);
const numG = (v, dec = 0) => (v === null || v === undefined || Number.isNaN(v)) ? "—"
  : new Intl.NumberFormat(T("es-AR", "en-US"), { minimumFractionDigits: dec, maximumFractionDigits: dec }).format(v);
function pesosG(v) {
  if (v === null || v === undefined) return "—";
  if (idiomaActual !== "en") return pesos(v);
  const abs = Math.abs(v);
  if (abs >= 1e9) return "ARS " + numG(v / 1e9, 1) + " bn";
  if (abs >= 1e6) return "ARS " + numG(v / 1e6, 1) + " M";
  return "ARS " + numG(v);
}
const conIdioma = (ruta) => idiomaActual === "en" ? ruta + "?lang=en" : ruta;
const VALORES_EN = { si: "yes", parcial: "partial", no: "no", cercana: "close", aceptable: "acceptable",
  marginal: "marginal", "no conforme": "nonconforming", ESTRUCTURADO: "structured", SEMI_ESTRUCTURADO: "semi structured",
  NO_LEGIBLE_POR_MAQUINA: "not machine readable", SIN_PUBLICACION: "not published" };
const valor = (v) => idiomaActual === "en" ? (VALORES_EN[v] || v) : v;
const msgCalculo = () => T(MSG_PRIMER_CALCULO, "Loading… the first calculation can take a few seconds.");

// ─── utilidades ───────────────────────────────────────────────────────────
const $ = (sel, raiz = document) => raiz.querySelector(sel);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v, dec = 0) => numG(v, dec);
function pesos(v) {
  if (v === null || v === undefined) return "—";
  if (idiomaActual === "en") return pesosG(v);
  const abs = Math.abs(v);
  if (abs >= 1e9) return "$ " + num(v / 1e9, 1) + " mil M";
  if (abs >= 1e6) return "$ " + num(v / 1e6, 1) + " M";
  return "$ " + num(v);
}
const fecha = (v) => v ? esc(String(v).slice(0, 10).split("-").reverse().join("/")) : "—";

function claseScore(v) {
  if (v === null || v === undefined) return "nd";
  if (v < 25) return "rojo";
  if (v < 75) return "ambar";
  return "verde";
}
function score(v, titulo = "") {
  const t = titulo ? ` title="${esc(titulo)}"` : "";
  if (v === null || v === undefined) return `<span class="score nd"${t}>—</span>`;
  return `<span class="score ${claseScore(v)}"${t}>${num(v, v % 1 ? 1 : 0)}</span>`;
}

function cargando(el, msg = T("Cargando…", "Loading…")) {
  el.innerHTML = `<div class="estado"><span class="spinner"></span>${esc(msg)}</div>`;
}
function error(el, err, reintentar) {
  // fetch rechaza con TypeError cuando no hay conexion con el servidor
  const motivo = err instanceof TypeError ? T("sin conexión con el servidor", "no connection to the server") : (err.message || err);
  el.innerHTML = `<div class="estado error">${T("No se pudieron cargar los datos", "Could not load the data")} (${esc(motivo)}).
    <br><button class="primario" type="button" style="margin-top:10px">${T("Reintentar", "Retry")}</button></div>`;
  $("button", el).addEventListener("click", reintentar);
}
const vacio = (msg) => `<div class="estado">${esc(msg)}</div>`;

async function api(ruta) {
  const resp = await fetch(ruta);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

// El primer pedido a /api/onc/* calcula todo COMPR.AR (~20 s): se avisa.
const MSG_PRIMER_CALCULO = "Cargando… el primer cálculo sobre todo COMPR.AR puede tardar unos 20 segundos.";

/** Tabla generica: cols = [{k, t, f(valor, fila) -> html, cls}] */
function tabla(cols, filas) {
  const head = cols.map((c) => `<th class="${c.cls || ""}">${esc(c.t)}</th>`).join("");
  const body = filas.map((f) => "<tr>" + cols.map((c) => {
    const v = f[c.k];
    return `<td class="${c.cls || ""}">${c.f ? c.f(v, f) : esc(v ?? "—")}</td>`;
  }).join("") + "</tr>").join("");
  return `<div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

function chipsIndicadores(fila) {
  return `<div class="chips">` + Object.entries(INDICADORES).map(([k, i]) =>
    score(fila[k], `${i.n}. ${nomInd(k)}`)).join("") + `</div>`;
}

// ─── datos compartidos ────────────────────────────────────────────────────
let resumenPromesa = null;
function resumen() {
  if (!resumenPromesa) resumenPromesa = api("/api/onc/resumen").catch((e) => { resumenPromesa = null; throw e; });
  return resumenPromesa;
}
function llenarEjercicios() {
  resumen().then((r) => {
    document.querySelectorAll("select[data-ejercicios]").forEach((sel) => {
      if (sel.options.length > 1) return;
      [...r.por_ejercicio].reverse().forEach((e) => sel.add(new Option(e.ejercicio, e.ejercicio)));
    });
  }).catch(() => {});
}

// ─── secciones ────────────────────────────────────────────────────────────
const graficos = {};
function grafico(id, config) {
  if (!window.Chart) return;
  if (graficos[id]) graficos[id].destroy();
  Chart.defaults.color = COLORES.texto;
  Chart.defaults.font.family = "'DM Sans', sans-serif";
  // sin animacion: en un grafico de datos no aporta, y si el navegador frena los
  // cuadros de animacion (pestaña en segundo plano) las barras quedan sin dibujar
  Chart.defaults.animation = false;
  graficos[id] = new Chart(document.getElementById(id), config);
}
const ejes = (extra = {}) => ({ x: { grid: { color: COLORES.grilla } }, y: { grid: { color: COLORES.grilla }, ...extra } });

async function cargarResumen() {
  const el = $("#resumen-contenido");
  cargando(el, msgCalculo());
  try {
    const r = await resumen();
    if (!r.procesos) { el.innerHTML = vacio(T("Todavía no hay procesos evaluados.", "No evaluated processes yet.")); return; }
    const rojas = r.banderas_rojas_por_indicador;
    el.innerHTML = `
      <div class="kpis">
        <div class="card kpi"><div class="valor">${num(r.procesos)}</div>
          <div class="etiqueta">${T("procesos evaluados", "evaluated processes")}</div>
          <div class="detalle">${esc(r.por_ejercicio[0]?.ejercicio)}–${esc(r.por_ejercicio.at(-1)?.ejercicio)}</div></div>
        <div class="card kpi"><div class="valor">${num(r.indice_promedio, 1)}</div>
          <div class="etiqueta">${T("índice de integridad promedio", "average integrity index")}</div><div class="detalle">${T("0 a 100, 100 = sin señales", "0 to 100, 100 = no signals")}</div></div>
        <div class="card kpi"><div class="valor">${num(r.pct_con_bandera_roja, 1)}%</div>
          <div class="etiqueta">${T("procesos con al menos una bandera roja", "processes with at least one red flag")}</div>
          <div class="detalle">${T("señales para revisar, no pruebas", "signals to review, not proof")}</div></div>
        <div class="card kpi"><div class="valor">6 <span style="font-size:1rem;color:var(--text-muted)">/ 11</span></div>
          <div class="etiqueta">${T("indicadores de D2.2 calculables", "D2.2 indicators that can be computed")}</div>
          <div class="detalle">${T("faltan datos de ofertas y domicilios", "no data on bids or addresses")}</div></div>
      </div>
      <div class="charts">
        <div class="card"><h3>${T("Índice promedio y procesos por ejercicio", "Average index and processes by year")}</h3><div class="chart-box"><canvas id="g-ejercicio"></canvas></div></div>
        <div class="card"><h3>${T("Distribución del índice de integridad", "Distribution of the integrity index")}</h3><div class="chart-box"><canvas id="g-distribucion"></canvas></div></div>
        <div class="card"><h3>${T("Procesos con bandera roja, por indicador", "Red-flagged processes, by indicator")}</h3><div class="chart-box"><canvas id="g-rojas"></canvas></div></div>
      </div>
      <p class="nota">${T("2016 es el año de puesta en marcha de COMPR.AR y el último ejercicio está incompleto: la ONC actualiza los datos cada seis meses.",
        "COMPR.AR started in 2016 and the latest year is incomplete: the Procurement Office updates the data every six months.")}</p>`;
    grafico("g-ejercicio", {
      data: {
        labels: r.por_ejercicio.map((e) => e.ejercicio),
        datasets: [
          { type: "line", label: T("Índice promedio", "Average index"), data: r.por_ejercicio.map((e) => e.indice_promedio),
            borderColor: COLORES.cyan, backgroundColor: COLORES.cyan, yAxisID: "y", tension: 0.3 },
          { type: "bar", label: T("Procesos", "Processes"), data: r.por_ejercicio.map((e) => e.procesos),
            backgroundColor: "rgba(59,130,246,0.35)", yAxisID: "y2" },
        ],
      },
      options: { maintainAspectRatio: false, scales: { ...ejes({ min: 60, max: 100, title: { display: true, text: T("índice", "index") } }),
        y2: { position: "right", grid: { display: false }, title: { display: true, text: T("procesos", "processes") } } } },
    });
    grafico("g-distribucion", {
      type: "bar",
      data: { labels: r.distribucion_indice.map((t) => `${t.desde}–${t.hasta}`),
        datasets: [{ label: T("Procesos", "Processes"), data: r.distribucion_indice.map((t) => t.procesos),
          backgroundColor: r.distribucion_indice.map((t) => t.hasta <= 30 ? COLORES.rojo : t.hasta <= 70 ? COLORES.ambar : COLORES.verde) }] },
      options: { maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: ejes() },
    });
    const claves = Object.keys(INDICADORES);
    grafico("g-rojas", {
      type: "bar",
      data: { labels: claves.map((k) => `${INDICADORES[k].n}. ${nomInd(k)}`),
        datasets: [{ label: T("Procesos con bandera roja", "Red-flagged processes"), data: claves.map((k) => rojas[k]), backgroundColor: COLORES.rojo }] },
      options: { indexAxis: "y", maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: ejes() },
    });
    llenarEjercicios();
  } catch (e) { error(el, e, cargarResumen); }
}

async function cargarProcesos() {
  const el = $("#procesos-contenido");
  const params = new URLSearchParams(new FormData($("#form-procesos")));
  for (const [k, v] of [...params]) if (!v) params.delete(k);
  cargando(el, msgCalculo());
  try {
    const filas = await api("/api/onc/procesos?" + params);
    if (!filas.length) { el.innerHTML = vacio(T("Ningún proceso cumple esos filtros.", "No process matches those filters.")); return; }
    el.innerHTML = tabla([
      { k: "numero_procedimiento", t: T("Proceso", "Process"), f: (v, f) => `<span class="mono">${esc(v)}</span><br><span class="nota">${esc(f.ejercicio)}</span>` },
      { k: "saf", t: T("Organismo", "Agency"), f: (v, f) => `${esc(v)}<span class="nota recorte" title="${esc(f.uoc)}">${esc(f.uoc)}</span>` },
      { k: "tipo_procedimiento", t: T("Tipo", "Type"), f: (v, f) => `${esc(v)}${f.apartado_directa ? `<br><span class="nota">${esc(f.apartado_directa)}</span>` : ""}` },
      { k: "objeto", t: T("Objeto", "Subject"), cls: "texto", f: (v) => { const s = String(v ?? ""); return `<span title="${esc(s)}">${esc(s.length > 120 ? s.slice(0, 120) + "…" : s)}</span>`; } },
      { k: "monto_adjudicado_ars", t: T("Adjudicado", "Awarded"), cls: "num", f: pesos },
      { k: "indice_integridad", t: T("Índice", "Index"), cls: "num", f: (v) => score(v, T("Índice de integridad", "Integrity index")) },
      { k: "_ind", t: T("Indicadores 3·4·5·7·8·9", "Indicators 3·4·5·7·8·9"), f: (_, f) => chipsIndicadores(f) },
    ], filas) + `<p class="nota">${num(filas.length)} ${T("procesos. Pasá el cursor sobre cada puntaje para ver qué indicador es; «—» = no calculable para ese proceso.",
      "processes. Hover over each score to see which indicator it is; «—» = cannot be computed for that process.")}</p>`;
  } catch (e) { error(el, e, cargarProcesos); }
}

async function cargarOrganismos() {
  const el = $("#organismos-contenido");
  const params = new URLSearchParams(new FormData($("#form-organismos")));
  for (const [k, v] of [...params]) if (!v) params.delete(k);
  cargando(el, msgCalculo());
  try {
    const filas = await api("/api/onc/organismos?" + params);
    if (!filas.length) { el.innerHTML = vacio(T("Ningún organismo alcanza el mínimo de procesos.", "No agency reaches the minimum number of processes.")); return; }
    el.innerHTML = tabla([
      { k: "saf", t: T("Organismo (SAF)", "Agency (SAF)") },
      { k: "procesos", t: T("Procesos", "Processes"), cls: "num", f: (v) => num(v) },
      { k: "indice_integridad", t: T("Índice", "Index"), cls: "num", f: (v) => score(v) },
      ...Object.entries(INDICADORES).map(([k, i]) => ({ k, t: `${i.n}. ${T(i.corto, CORTOS_EN[k])}`, cls: "num", f: (v) => score(v, nomInd(k)) })),
      { k: "pct_procesos_con_alguna_bandera_roja", t: T("% con bandera roja", "% red-flagged"), cls: "num", f: (v) => num(v, 1) + "%" },
    ], filas);
  } catch (e) { error(el, e, cargarOrganismos); }
}

async function cargarProveedores() {
  const el = $("#proveedores-contenido");
  cargando(el, msgCalculo());
  try {
    const filas = await api("/api/onc/proveedores?limit=300");
    if (!filas.length) { el.innerHTML = vacio(T("No hay proveedores con suficientes procesos.", "No suppliers with enough processes.")); return; }
    el.innerHTML = tabla([
      { k: "proveedor", t: T("Proveedor", "Supplier") },
      { k: "cuit", t: T("CUIT", "Tax ID"), cls: "mono" },
      { k: "procesos", t: T("Procesos", "Processes"), cls: "num", f: (v) => num(v) },
      { k: "rubros_distintos", t: T("Rubros distintos", "Distinct categories"), cls: "num", f: (v) => num(v) },
      { k: "rubros_por_proceso", t: T("Rubros por proceso", "Categories per process"), cls: "num", f: (v) => num(v, 2) },
      { k: "ind_mercados_distintos", t: T("Puntaje (9)", "Score (9)"), cls: "num", f: (v) => score(v) },
    ], filas) + `<p class="nota">${T("Los rubros son los del proceso, no los de cada renglón: es una aproximación.", "Categories are those of the process, not of each line item: an approximation.")}</p>`;
  } catch (e) { error(el, e, cargarProveedores); }
}

async function cargarBenford() {
  const el = $("#benford-contenido");
  cargando(el, msgCalculo());
  try {
    const filas = await api("/api/onc/benford");
    if (!filas.length) { el.innerHTML = vacio(T("Ninguna unidad compradora tiene montos suficientes.", "No purchasing unit has enough amounts.")); return; }
    const conAlerta = filas.filter((f) => f.ind_benford < 100);
    el.innerHTML = `<p class="nota" style="margin-bottom:10px">${num(filas.length)} ${T("unidades compradoras con 30 montos o más;", "purchasing units with 30 amounts or more;")}
        ${num(conAlerta.length)} ${T("con alerta. Se muestran primero las de mayor desvío.", "flagged. Largest deviations first.")}</p>` + tabla([
      { k: "saf", t: T("Organismo (SAF)", "Agency (SAF)") },
      { k: "nro_uoc", t: "UOC", cls: "mono" },
      { k: "montos_analizados", t: T("Montos", "Amounts"), cls: "num", f: (v) => num(v) },
      { k: "chi_cuadrado", t: "Chi²", cls: "num", f: (v) => num(v, 1) },
      { k: "mad", t: "MAD", cls: "num", f: (v) => num(v, 4) },
      { k: "conformidad_nigrini", t: T("Conformidad (Nigrini)", "Conformity (Nigrini)"), f: (v) => esc(valor(v)) },
      { k: "ind_benford", t: T("Puntaje (7)", "Score (7)"), cls: "num", f: (v) => score(v) },
    ], filas.slice(0, 300));
  } catch (e) { error(el, e, cargarBenford); }
}

async function cargarMetodologia() {
  const el = $("#metodologia-contenido");
  cargando(el, msgCalculo());
  try {
    const m = await api(conIdioma("/api/onc/metodologia"));
    const disp = m.disponibilidad_por_indicador_pct;
    const motivo = Object.fromEntries(Object.entries(m.no_disponibles).map(([k, v]) => [parseInt(k, 10), v]));
    const porNumero = Object.fromEntries(Object.entries(INDICADORES).map(([k, i]) => [i.n, k]));
    const filas = TODOS_D22.map(([n, nombre]) => {
      const clave = porNumero[n];
      return { n, nombre: T(nombre, D22_EN[n - 1]), estado: clave ? "si" : n === 2 ? "na" : "no",
        detalle: clave ? T(`Calculado en el ${num(disp[clave], 1)}% de los procesos`, `Computed for ${num(disp[clave], 1)}% of processes`) : (motivo[n] || "") };
    });
    const alc = m.alcance;
    const vm = m.variables_minimas;
    el.innerHTML = `
      <h3>${T("Los 11 indicadores de D2.2", "The 11 D2.2 indicators")}</h3>
      ${tabla([
        { k: "n", t: "#", cls: "num" },
        { k: "nombre", t: T("Indicador", "Indicator") },
        { k: "estado", t: T("Estado", "Status"), f: (v) => ({ si: `<span class="tag si">${T("calculado", "computed")}</span>`,
          na: `<span class="tag parcial">${T("no aplica", "not applicable")}</span>`, no: `<span class="tag no">${T("sin datos", "no data")}</span>` }[v]) },
        { k: "detalle", t: T("Detalle", "Detail"), cls: "texto" },
      ], filas)}
      <h3>${T("Escala e índice", "Scale and index")}</h3>
      <div class="prosa"><p>${esc(m.escala)}</p>
        <p><strong>${T("Días hábiles:", "Business days:")}</strong> ${esc(m.dias_habiles.criterio)}.</p>
        <p><strong>${T("Monedas:", "Currencies:")}</strong> ${esc(m.monedas.criterio)}</p>
        <p><strong>${T("Plazos y mercados distintos", "Periods and distinct markets")}</strong> ${T("se puntúan por cuantiles dentro de cada tipo de procedimiento (los umbrales salen de los datos, como en opentender). Empates:",
          "are scored by quantiles within each procedure type (thresholds come from the data, as in opentender). Ties:")} ${esc(m.parametros.empates_en_el_corte)}.</p></div>
      <h3>${T("Alcance de los datos", "Data coverage")}</h3>
      <div class="grid2">
        <div class="card"><strong>${T("Cubre", "Covers")}</strong><p class="prosa">${esc(alc.cubre)}.</p>
          <p class="nota">${esc(alc.periodo.nota)}.</p></div>
        <div class="card"><strong>${T("No cubre", "Does not cover")}</strong><ul class="prosa" style="padding-left:18px">${alc.no_cubre.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
        <div class="card"><strong>${T("Etapas del ciclo de compra", "Procurement cycle stages")}</strong><ul class="prosa" style="padding-left:18px">
          ${["llamado", "adjudicacion", "ejecucion"].filter((k) => k in alc.ciclo_de_compra).map((k) =>
            `<li><strong>${esc({ llamado: T("Llamado", "Call"), adjudicacion: T("Adjudicación", "Award"), ejecucion: T("Ejecución", "Performance") }[k])}:</strong> ${esc(alc.ciclo_de_compra[k])}</li>`).join("")}</ul></div>
      </div>
      <h3>${T("Variables mínimas de D2.2 (Apéndice 1)", "D2.2 minimum variables (Appendix 1)")}</h3>
      <p class="nota" style="margin-bottom:10px">${T("Disponibles", "Available")}: ${vm.resumen.si} · ${T("parciales", "partial")}: ${vm.resumen.parcial} ·
        ${T("ausentes", "missing")}: ${vm.resumen.no}, ${T("de", "of")} ${vm.variables.length}.</p>
      ${tabla([
        { k: "grupo", t: T("Grupo", "Group") },
        { k: "variable", t: "Variable" },
        { k: "disponible", t: T("En COMPR.AR", "In COMPR.AR"), f: (v) => `<span class="tag ${esc(v)}">${esc(valor(v))}</span>` },
        { k: "columna_compr_ar", t: T("Columna", "Column"), cls: "mono" },
        { k: "nota", t: T("Nota", "Note"), cls: "texto" },
      ], vm.variables)}
      <details><summary>${T("Umbrales calculados y parámetros (JSON)", "Computed thresholds and parameters (JSON)")}</summary>
        <pre class="nota" style="white-space:pre-wrap">${esc(JSON.stringify({ umbrales: m.umbrales_calculados, parametros: m.parametros }, null, 2))}</pre></details>`;
  } catch (e) { error(el, e, cargarMetodologia); }
}

async function cargarCalidad() {
  const el = $("#calidad-contenido");
  cargando(el, msgCalculo());
  try {
    const [c, v] = await Promise.all([api(conIdioma("/api/onc/calidad")), api(conIdioma("/api/onc/validacion"))]);
    const errores = [
      [T("Duplicación", "Duplication"), T("Adjudicaciones idénticas en todas las columnas", "Awards identical in every column"), c.duplicacion.adjudicaciones_filas_identicas, c.duplicacion.tratamiento],
      [T("Contradicción", "Contradiction"), T("Apertura anterior a la publicación", "Opening before publication"), c.contradiccion.apertura_antes_de_publicacion, c.contradiccion.tratamiento],
      [T("Contradicción", "Contradiction"), T("Adjudicación anterior a la apertura", "Award before opening"), c.contradiccion.adjudicacion_antes_de_apertura, c.contradiccion.tratamiento],
      [T("Formato", "Format"), T("CUIT con el dígito verificador repetido", "Tax ID with a repeated check digit"), c.formato.cuit_dv_repetido_corregido, c.formato.tratamiento],
      [T("Formato", "Format"), T("CUIT de otro formato (exterior, documentos)", "Tax ID in another format (foreign, ID documents)"), c.formato.cuit_otro_formato, T("se usan tal cual como clave", "used as they are as the key")],
      [T("Atípico", "Outlier"), T("Adjudicaciones con monto ≤ 0", "Awards with amount ≤ 0"), c.atipicos.adjudicaciones_monto_no_positivo, c.atipicos.tratamiento],
      [T("Referencial", "Referential"), T("Adjudicaciones sin convocatoria", "Awards without a call"), c.integridad_referencial.adjudicaciones_sin_convocatoria, T("quedan fuera de los indicadores por proceso", "left out of the per-process indicators")],
      [T("Alcance", "Scope"), T("Adjudicaciones de ventas del Estado", "Awards of State sales"), c.integridad_referencial.adjudicaciones_de_ventas_del_estado_excluidas, T("excluidas a propósito", "excluded on purpose")],
    ].map(([tipo, detalle, cantidad, tratamiento]) => ({ tipo, detalle, cantidad, tratamiento }));
    const faltantes = Object.entries(c.faltantes).flatMap(([tabla_, vars]) =>
      Object.entries(vars).map(([variable, i]) => ({ tabla: tabla_, variable, ...i })));
    const peor = faltantes.reduce((a, b) => (b.pct_faltante > a.pct_faltante ? b : a), faltantes[0]);
    const maxR = Math.max(...v.pares.map((p) => Math.abs(p.spearman)));
    el.innerHTML = `
      <div class="kpis">
        <div class="card kpi"><div class="valor">${num(c.filas.convocatorias_compra)}</div><div class="etiqueta">${T("convocatorias de compra", "procurement calls")}</div></div>
        <div class="card kpi"><div class="valor">${num(c.filas.adjudicaciones_compra)}</div><div class="etiqueta">${T("filas de adjudicación", "award rows")}</div></div>
        <div class="card kpi"><div class="valor">${num(peor.pct_faltante, 1)}%</div>
          <div class="etiqueta">${T("mayor tasa de faltantes", "highest missing rate")}</div><div class="detalle">${esc(peor.variable)} · ${T("D2.2 acepta menos de 10%", "D2.2 accepts under 10%")}</div></div>
        <div class="card kpi"><div class="valor">${num(maxR, 2)}</div>
          <div class="etiqueta">${T("mayor correlación entre indicadores", "highest correlation between indicators")}</div><div class="detalle">${T("colineal desde 0,9", "collinear from 0.9")}</div></div>
      </div>
      <h3>${T("Errores en los datos (Apéndice 2 de D2.2) y qué se hace con cada uno", "Data errors (D2.2 Appendix 2) and how each is handled")}</h3>
      ${tabla([
        { k: "tipo", t: T("Tipo", "Type") }, { k: "detalle", t: T("Detalle", "Detail") },
        { k: "cantidad", t: T("Cantidad", "Count"), cls: "num", f: (x) => num(x) }, { k: "tratamiento", t: T("Tratamiento", "Handling"), cls: "texto" },
      ], errores)}
      <h3>${T("Validación de los indicadores (D2.2, 6.4 y 6.7)", "Indicator validation (D2.2, 6.4 and 6.7)")}</h3>
      <p class="prosa">${esc(v.criterio)} ${v.pares_con_alerta.length ? "" : T("Ningún par de indicadores está colineal: cada uno aporta información propia al índice.", "No pair of indicators is collinear: each adds its own information to the index.")}</p>
      ${tabla([
        { k: "k", t: T("Indicador", "Indicator"), f: (k) => `${INDICADORES[k].n}. ${esc(nomInd(k))}` },
        { k: "procesos_con_valor", t: T("Procesos", "Processes"), cls: "num", f: (x) => num(x) },
        { k: "media", t: T("Media", "Mean"), cls: "num", f: (x) => num(x, 1) },
        { k: "pct_bandera_roja", t: T("% bandera roja", "% red-flagged"), cls: "num", f: (x) => num(x, 2) + "%" },
        { k: "alerta", t: T("Observación", "Remark"), cls: "texto", f: (x, f) => x ? `${esc(x)}${f.explicacion ? `<details><summary>${T("por qué", "why")}</summary>${esc(f.explicacion)}</details>` : ""}` : "—" },
      ], Object.entries(v.por_indicador).map(([k, i]) => ({ k, ...i })).sort((a, b) => INDICADORES[a.k].n - INDICADORES[b.k].n))}
      <details><summary>${T("Faltantes por variable", "Missing values by variable")}</summary>${tabla([
        { k: "tabla", t: T("Tabla", "Table") }, { k: "variable", t: "Variable", cls: "mono" },
        { k: "pct_faltante", t: T("% faltante", "% missing"), cls: "num", f: (x) => num(x, 2) + "%" },
        { k: "aceptable", t: "< 10%", f: (x) => x ? `<span class="tag si">${T("sí", "yes")}</span>` : `<span class="tag no">no</span>` },
      ], faltantes)}</details>`;
  } catch (e) { error(el, e, cargarCalidad); }
}

async function cargarFuentes() {
  const el = $("#fuentes-contenido");
  cargando(el);
  try {
    const a = await api(conIdioma("/api/accesibilidad"));
    const claseNivel = { ESTRUCTURADO: "si", SEMI_ESTRUCTURADO: "parcial" };
    const siNo = (x) => x === true ? T("sí", "yes") : x === false ? "no" : esc(x);
    el.innerHTML = `<p class="prosa">${esc(a.criterio)}</p>
      <div class="grid2" style="margin-top:14px">` + Object.entries(a.fichas).map(([fuente, f]) => `
        <div class="card">
          <div style="display:flex;justify-content:space-between;gap:8px;align-items:baseline">
            <strong>${esc(fuente)}</strong><span class="tag ${claseNivel[f.nivel] || "no"}">${esc(idiomaActual === "en" ? valor(f.nivel) : f.nivel.replaceAll("_", " ").toLowerCase())}</span></div>
          <p class="nota">${esc(f.formato)}</p>
          <p class="prosa" style="font-size:0.85rem;margin-top:8px">${esc(f.justificacion)}</p>
          <details><summary>${T("Campos técnicos", "Technical fields")}</summary><ul class="nota" style="padding-left:18px">
            <li>${T("Autenticación:", "Authentication:")} ${siNo(f.requiere_autenticacion)}</li>
            <li>${T("User-Agent especial:", "Special User-Agent:")} ${siNo(f.requiere_user_agent_no_estandar)}</li>
            <li>${T("Documentada:", "Documented:")} ${siNo(f.documentada_publicamente)}</li>
            <li>${T("Estable entre consultas:", "Stable between requests:")} ${siNo(f.estable_entre_requests)}</li>
          </ul></details>
        </div>`).join("") + `</div>`;
  } catch (e) { error(el, e, cargarFuentes); }
}

// ─── grafos (SVG sin librerias) ───────────────────────────────────────────
const SVG_NS = "http://www.w3.org/2000/svg";
function svgEl(tag, attrs = {}, titulo = "") {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (titulo) { const t = document.createElementNS(SVG_NS, "title"); t.textContent = titulo; el.appendChild(t); }
  return el;
}

/** Red de correlaciones: nodos = indicadores en circulo, aristas = Spearman. */
function grafoCorrelaciones(el, v) {
  const claves = Object.keys(INDICADORES).filter((k) => v.por_indicador?.[k]);
  if (claves.length < 2) { el.innerHTML = vacio(T("No hay indicadores suficientes para armar la red.", "Not enough indicators to build the network.")); return; }
  const W = 760, H = 440, cx = W / 2, cy = H / 2, R = 160;
  const pos = Object.fromEntries(claves.map((k, i) => {
    const a = -Math.PI / 2 + (2 * Math.PI * i) / claves.length;
    return [k, { x: cx + R * Math.cos(a), y: cy + R * Math.sin(a), a }];
  }));
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "grafo", role: "img",
    "aria-label": T("Red de correlaciones de Spearman entre los indicadores", "Spearman correlation network between indicators") });
  const pares = (v.pares || []).filter((p) => pos[p.indicador_a] && pos[p.indicador_b] && Math.abs(p.spearman) >= 0.05)
    .sort((a, b) => Math.abs(a.spearman) - Math.abs(b.spearman));
  const nombre = (k) => `${INDICADORES[k].n}. ${nomInd(k)}`;
  for (const p of pares) {
    const a = pos[p.indicador_a], b = pos[p.indicador_b], r = p.spearman;
    const color = Math.abs(r) >= 0.9 ? COLORES.rojo : r >= 0 ? COLORES.azul : COLORES.ambar;
    svg.appendChild(svgEl("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y, stroke: color,
      "stroke-width": (1 + 11 * Math.abs(r)).toFixed(1), "stroke-opacity": (0.35 + 0.6 * Math.abs(r)).toFixed(2),
      "stroke-linecap": "round", class: "arista" },
      `${nombre(p.indicador_a)} ↔ ${nombre(p.indicador_b)}\nSpearman r = ${numG(r, 3)} · ${numG(p.procesos)} ${T("procesos", "processes")}`));
    // la etiqueta del valor solo en las aristas que se notan
    if (Math.abs(r) >= 0.2) {
      const t = svgEl("text", { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 - 4, class: "valor-arista", "text-anchor": "middle" });
      t.textContent = numG(r, 2);
      svg.appendChild(t);
    }
  }
  const pcts = claves.map((k) => v.por_indicador[k].pct_bandera_roja ?? 0);
  const maxPct = Math.max(...pcts, 1);
  claves.forEach((k) => {
    const { x, y, a } = pos[k], ind = INDICADORES[k], d = v.por_indicador[k];
    const radio = 16 + 22 * Math.sqrt((d.pct_bandera_roja ?? 0) / maxPct);
    const g = svgEl("g", { class: "nodo" }, `${nombre(k)}\n${T("% con bandera roja", "% red-flagged")}: ${numG(d.pct_bandera_roja, 2)}%\n` +
      `${T("media", "mean")}: ${numG(d.media, 1)} · ${numG(d.procesos_con_valor)} ${T("procesos", "processes")}`);
    g.appendChild(svgEl("circle", { cx: x, cy: y, r: radio.toFixed(1), fill: "#ffffff",
      stroke: d.pct_bandera_roja > 0 ? COLORES.rojo : COLORES.cyan, "stroke-width": 2 }));
    const n = svgEl("text", { x, y: y + 5, "text-anchor": "middle", class: "num-nodo" });
    n.textContent = ind.n;
    g.appendChild(n);
    const ex = x + (radio + 10) * Math.cos(a), ey = y + (radio + 10) * Math.sin(a);
    const ancla = Math.abs(Math.cos(a)) < 0.3 ? "middle" : Math.cos(a) > 0 ? "start" : "end";
    const et = svgEl("text", { x: ex, y: ey + (Math.sin(a) > 0.3 ? 12 : Math.sin(a) < -0.3 ? -4 : 4),
      "text-anchor": ancla, class: "etiqueta-nodo" });
    et.textContent = nomInd(k);
    g.appendChild(et);
    svg.appendChild(g);
  });
  el.innerHTML = "";
  el.appendChild(svg);
  const alerta = v.pares_con_alerta?.length;
  const col = (k) => `${INDICADORES[k]?.n}. ${esc(nomInd(k))}`;
  el.insertAdjacentHTML("beforeend", `<p class="nota">${alerta
    ? T(`${numG(alerta)} par(es) colineales: esos indicadores miden casi lo mismo.`, `${numG(alerta)} collinear pair(s): those indicators measure almost the same thing.`)
    : T("Ningún par llega a |r| ≥ 0,9: cada indicador aporta información propia al índice.", "No pair reaches |r| ≥ 0.9: each indicator adds its own information to the index.")}</p>
    <details><summary>${T("Tabla de correlaciones", "Correlation table")}</summary>${tabla([
      { k: "indicador_a", t: T("Indicador A", "Indicator A"), f: col },
      { k: "indicador_b", t: T("Indicador B", "Indicator B"), f: col },
      { k: "spearman", t: "Spearman", cls: "num", f: (x) => numG(x, 3) },
      { k: "procesos", t: T("Procesos", "Processes"), cls: "num", f: (x) => numG(x) },
    ], [...(v.pares || [])].sort((a, b) => Math.abs(b.spearman) - Math.abs(a.spearman)))}</details>`);
}

/** Flujo de datos: grafo dirigido en columnas fuente -> dato -> indicador -> indice.
    Cada nodo: [id, nombre en español, nombre en ingles, tipo]. */
const FLUJO = {
  columnas: [
    [["conv", "Convocatorias COMPR.AR", "COMPR.AR calls", "fuente"], ["adj", "Adjudicaciones COMPR.AR", "COMPR.AR awards", "fuente"],
      ["bcra", "Tipo de cambio BCRA", "BCRA exchange rate", "ref"], ["fer", "Feriados nacionales", "National holidays", "ref"]],
    [["tipo", "Tipo de procedimiento", "Procedure type", "dato"], ["fechas", "Fechas (publ., apertura, adj.)", "Dates (publ., opening, award)", "dato"],
      ["montos", "Montos en pesos", "Amounts in pesos", "dato"], ["prov", "Proveedor (CUIT) y rubro", "Supplier (tax ID), category", "dato"]],
    Object.entries(INDICADORES).map(([k, i]) => [k, `${i.n}. ${i.etiqueta || i.nombre}`, `${i.n}. ${INDICADORES_EN[k]}`, "ind"]),
    [["indice", "Índice de integridad", "Integrity index", "fin"], ["banderas", "Banderas rojas (< 25)", "Red flags (< 25)", "fin"]],
  ],
  aristas: [
    ["conv", "tipo"], ["conv", "fechas"], ["adj", "fechas"], ["adj", "montos"], ["adj", "prov"], ["bcra", "montos"],
    ["fer", "fechas"], ["tipo", "ind_tipo_procedimiento"], ["fechas", "ind_plazo_publicacion"],
    ["fechas", "ind_plazo_decision"], ["tipo", "ind_plazo_publicacion"], ["tipo", "ind_plazo_decision"],
    ["montos", "ind_benford"], ["montos", "ind_participacion_proveedor"], ["prov", "ind_participacion_proveedor"],
    ["prov", "ind_mercados_distintos"],
    ...Object.keys(INDICADORES).flatMap((k) => [[k, "indice"], [k, "banderas"]]),
  ],
};
function grafoFlujo(el) {
  const W = 900, colX = [20, 250, 480, 720], anchoNodo = [180, 180, 200, 165], altoNodo = 34;
  const H = Math.max(...FLUJO.columnas.map((c) => c.length)) * 52 + 20;
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "grafo flujo", role: "img",
    "aria-label": T("Flujo de datos desde las fuentes hasta el índice de integridad", "Data flow from the sources to the integrity index") });
  const defs = svgEl("defs");
  const marca = svgEl("marker", { id: "flecha", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto" });
  marca.appendChild(svgEl("path", { d: "M0,0 L10,5 L0,10 z", fill: COLORES.texto }));
  defs.appendChild(marca);
  svg.appendChild(defs);
  const pos = {};
  FLUJO.columnas.forEach((col, c) => {
    const paso = (H - 20) / col.length;
    col.forEach(([id], i) => { pos[id] = { x: colX[c], y: 10 + paso * i + (paso - altoNodo) / 2, w: anchoNodo[c] }; });
  });
  for (const [a, b] of FLUJO.aristas) {
    const p = pos[a], q = pos[b];
    const x1 = p.x + p.w, y1 = p.y + altoNodo / 2, x2 = q.x - 2, y2 = q.y + altoNodo / 2, m = (x1 + x2) / 2;
    svg.appendChild(svgEl("path", { d: `M${x1},${y1} C${m},${y1} ${m},${y2} ${x2},${y2}`, fill: "none",
      stroke: COLORES.texto, "stroke-opacity": 0.45, "stroke-width": 1.3, "marker-end": "url(#flecha)" }));
  }
  const estilo = { fuente: [COLORES.azul, ""], ref: [COLORES.texto, "4 3"], ind: [COLORES.cyan, ""],
    fin: [COLORES.verde, ""], dato: [COLORES.texto, ""] };
  FLUJO.columnas.flat().forEach(([id, es, en, tipo]) => {
    const texto = T(es, en);
    const p = pos[id], [color, guiones] = estilo[tipo];
    const g = svgEl("g", { class: "nodo" }, texto);
    g.appendChild(svgEl("rect", { x: p.x, y: p.y, width: p.w, height: altoNodo, rx: 7, fill: "#ffffff",
      stroke: color, "stroke-width": 1.5, "stroke-dasharray": guiones }));
    const t = svgEl("text", { x: p.x + p.w / 2, y: p.y + altoNodo / 2 + 4, "text-anchor": "middle", class: "etiqueta-flujo" });
    t.textContent = texto;
    g.appendChild(t);
    svg.appendChild(g);
  });
  el.innerHTML = "";
  el.appendChild(svg);
}

const nombreCorto = (s, max = 34) => { s = String(s ?? "").replace(/^\d+\s*-\s*/, ""); return s.length > max ? s.slice(0, max - 1) + "…" : s; };
const colorRojas = (pct) => pct >= 75 ? COLORES.rojo : pct >= 25 ? COLORES.ambar : "#64748b";

/** Dos columnas (organismos a la izquierda, proveedores a la derecha): asi todos
    los nodos llevan su nombre sin pisarse. Los proveedores se ordenan por la
    posicion media de sus organismos para cruzar menos lineas. */
function dibujarRed(el, g, alClic) {
  const { nodos, aristas } = g;
  if (!aristas.length) { el.innerHTML = vacio(T("No hay adjudicaciones para ese filtro.", "No awards for that filter.")); return; }
  const orgs = nodos.filter((d) => d.tipo === "organismo").sort((a, b) => b.monto_ars - a.monto_ars);
  const provs = nodos.filter((d) => d.tipo !== "organismo");
  const fila = new Map(orgs.map((d, i) => [d.id, (i + 0.5) / orgs.length]));
  const medio = new Map(provs.map((p) => {
    const ys = aristas.filter((a) => a.destino === p.id).map((a) => fila.get(a.origen));
    return [p.id, ys.reduce((s, y) => s + y, 0) / (ys.length || 1)];
  }));
  provs.sort((a, b) => medio.get(a.id) - medio.get(b.id) || b.monto_ars - a.monto_ars);
  const W = 900, H = Math.max(orgs.length, provs.length, 6) * 22 + 20;
  const ubicar = (lista, x) => lista.forEach((d, i) => { d.x = x; d.y = 10 + (H - 20) * (i + 0.5) / lista.length; });
  ubicar(orgs, 340);
  ubicar(provs, 560);
  const porId = new Map(nodos.map((d) => [d.id, d]));
  const maxMontoA = Math.max(...aristas.map((a) => a.monto_ars || 0), 1);
  const maxMontoN = Math.max(...nodos.map((d) => d.monto_ars || 0), 1);
  const radio = (d) => 4 + 5 * Math.sqrt((d.monto_ars || 0) / maxMontoN);
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "grafo red", role: "img",
    "aria-label": T(`Red de ${nodos.length} nodos y ${aristas.length} aristas entre organismos y proveedores`,
      `Network of ${nodos.length} nodes and ${aristas.length} edges between agencies and suppliers`) });
  for (const a of aristas) {
    const s = porId.get(a.origen), p = porId.get(a.destino);
    svg.appendChild(svgEl("line", { x1: s.x, y1: s.y, x2: p.x, y2: p.y, stroke: colorRojas(a.pct_bandera_roja),
      "stroke-width": (0.8 + 7 * Math.sqrt((a.monto_ars || 0) / maxMontoA)).toFixed(1), "stroke-opacity": 0.55,
      "stroke-linecap": "round", class: "arista" },
      `${nombreCorto(s.nombre, 60)} → ${p.nombre}\n${numG(a.procesos)} ${T("procesos", "processes")} · ${pesosG(a.monto_ars)}` +
      `\n${numG(a.pct_gasto_saf, 1)}% ${T("del gasto del organismo", "of the agency's spending")} · ${numG(a.pct_bandera_roja, 1)}% ${T("con bandera roja", "red-flagged")}` +
      `\n${T("índice promedio", "average index")} ${numG(a.indice_promedio, 1)}`));
  }
  for (const d of nodos) {
    const esOrg = d.tipo === "organismo", r = radio(d);
    const roja9 = !esOrg && d.ind_mercados_distintos !== null && d.ind_mercados_distintos !== undefined
      && d.ind_mercados_distintos < 25;
    const gN = svgEl("g", { class: "nodo clic", tabindex: 0, role: "button" },
      `${d.nombre}\n${esOrg ? "SAF " : "CUIT "}${d.clave}\n${numG(d.procesos)} ${T("procesos", "processes")} · ${pesosG(d.monto_ars)}` +
      `\n${numG(d.grado)} ${esOrg ? T("proveedores", "suppliers") : T("organismos", "agencies")} ${T("en este grafo", "in this graph")}` +
      (!esOrg ? `\n${T("mercados distintos (9)", "distinct markets (9)")}: ${d.ind_mercados_distintos ?? "—"}` : "") +
      `\n${T("clic: ver su red", "click: see its network")}`);
    gN.appendChild(esOrg
      ? svgEl("rect", { x: d.x - r, y: d.y - r, width: 2 * r, height: 2 * r, rx: 2, fill: COLORES.azul, "fill-opacity": 0.85,
          stroke: "#1d4ed8", "stroke-width": 1 })
      : svgEl("circle", { cx: d.x, cy: d.y, r, fill: COLORES.cyan, "fill-opacity": 0.85,
          stroke: roja9 ? COLORES.rojo : "#0e7490", "stroke-width": roja9 ? 3 : 1 }));
    const t = svgEl("text", { x: esOrg ? d.x - r - 6 : d.x + r + 6, y: d.y + 4, "text-anchor": esOrg ? "end" : "start",
      class: "etiqueta-red" + (esOrg ? " org" : "") });
    t.textContent = nombreCorto(d.nombre, 52);
    gN.appendChild(t);
    const ir = () => alClic(d);
    gN.addEventListener("click", ir);
    gN.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); ir(); } });
    svg.appendChild(gN);
  }
  el.innerHTML = "";
  el.appendChild(svg);
}

const red = { historial: [], pedido: 0 };
async function cargarRed(params, titulo, empujar = true) {
  const el = $("#grafo-red");
  // dos clics seguidos: si la respuesta del primero llega despues, no debe
  // pisar el grafo del segundo
  const pedido = ++red.pedido;
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v !== undefined && v !== null));
  if (empujar) red.historial.push({ params, titulo });
  const form = $("#form-red");
  form.saf.value = params.saf || ""; form.cuit.value = params.cuit || "";
  if (params.limit) form.limit.value = [...form.limit.options].some((o) => o.value == params.limit) ? params.limit : "300";
  cargando(el, msgCalculo());
  try {
    const g = await api("/api/onc/red?" + q);
    if (pedido !== red.pedido) return;
    const atras = red.historial.length > 1 ? `<button type="button" class="secundario" id="red-atras">← ${T("volver", "back")}</button>` : "";
    el.innerHTML = `<div class="red-cabecera">${atras}<strong>${esc(T(titulo.es, titulo.en))}</strong>
      <span class="nota">${numG(g.nodos.length)} ${T("nodos", "nodes")} · ${numG(g.aristas.length)} ${T("aristas", "edges")}</span></div><div class="red-lienzo"></div>`;
    $("#red-atras", el)?.addEventListener("click", () => {
      red.historial.pop();
      const prev = red.historial[red.historial.length - 1];
      cargarRed(prev.params, prev.titulo, false);
    });
    dibujarRed($(".red-lienzo", el), g, (d) => {
      const n = d.tipo === "organismo" ? nombreCorto(d.nombre, 60) : d.nombre;
      cargarRed(d.tipo === "organismo" ? { saf: d.clave, limit: 40 } : { cuit: d.clave, limit: 300 },
        d.tipo === "organismo" ? { es: `Red del organismo ${n}`, en: `Network of agency ${n}` }
          : { es: `Red del proveedor ${n}`, en: `Network of supplier ${n}` });
    });
    if (g.aristas.length) {
      el.insertAdjacentHTML("beforeend", `<details><summary>${T("Tabla de aristas", "Edge table")}</summary>${tabla([
        { k: "origen", t: T("Organismo", "Agency"), f: (v) => esc(nombreCorto(g.nodos.find((n) => n.id === v)?.nombre, 60)) },
        { k: "destino", t: T("Proveedor", "Supplier"), f: (v) => esc(g.nodos.find((n) => n.id === v)?.nombre) },
        { k: "procesos", t: T("Procesos", "Processes"), cls: "num", f: (x) => numG(x) },
        { k: "monto_ars", t: T("Monto", "Amount"), cls: "num", f: pesosG },
        { k: "pct_gasto_saf", t: T("% del gasto del SAF", "% of SAF spending"), cls: "num", f: (x) => numG(x, 1) + "%" },
        { k: "pct_bandera_roja", t: T("% con bandera roja", "% red-flagged"), cls: "num", f: (x) => numG(x, 1) + "%" },
        { k: "indice_promedio", t: T("Índice", "Index"), cls: "num", f: (x) => score(x) },
      ], g.aristas)}</details>`);
    }
  } catch (e) { if (pedido === red.pedido) error(el, e, () => cargarRed(params, titulo, false)); }
}

async function cargarEjemplosRed() {
  const el = $("#red-ejemplos");
  try {
    const ejemplos = await api("/api/onc/red/ejemplos");
    const titulo = (e) => T(e.titulo, e.titulo_en || e.titulo);
    const desc = (e) => T(e.descripcion, e.descripcion_en || e.descripcion);
    el.innerHTML = `<span class="nota">${T("Ejemplos:", "Examples:")}</span>` + ejemplos.map((e, i) =>
      `<button type="button" class="ejemplo" data-i="${i}" title="${esc(desc(e))}">${esc(titulo(e))}</button>`).join("");
    el.querySelectorAll("button.ejemplo").forEach((b) => b.addEventListener("click", () => {
      const e = ejemplos[b.dataset.i];
      red.historial = [];
      cargarRed(e.parametros, { es: e.titulo, en: e.titulo_en || e.titulo });
      $("#red-descripcion")?.remove();
      el.insertAdjacentHTML("beforeend", `<p class="nota" id="red-descripcion">${esc(desc(e))}</p>`);
    }));
    return ejemplos;
  } catch (e) { el.innerHTML = ""; return []; }
}

const validacion = { datos: null };
async function cargarCorrelaciones() {
  const el = $("#grafo-correlaciones");
  cargando(el, msgCalculo());
  try {
    validacion.datos = validacion.datos || await api("/api/onc/validacion");
    grafoCorrelaciones(el, validacion.datos);
  } catch (e) { error(el, e, cargarCorrelaciones); }
}

async function cargarGrafos() {
  grafoFlujo($("#grafo-flujo"));
  const ejemplos = await cargarEjemplosRed();
  const actual = red.historial[red.historial.length - 1];
  if (actual) cargarRed(actual.params, actual.titulo, false);
  else {
    const e = ejemplos[0] || { parametros: { limit: 20 }, titulo: "Las 20 relaciones de mayor monto", titulo_en: "The 20 largest relationships by amount" };
    cargarRed(e.parametros, { es: e.titulo, en: e.titulo_en || e.titulo });
  }
  cargarCorrelaciones();
}

// ─── manual y grafos: español / ingles ────────────────────────────────────
function cambiarIdioma(idioma) {
  idiomaActual = idioma === "en" ? "en" : "es";
  const en = idiomaActual === "en";
  document.documentElement.lang = idiomaActual;
  document.querySelectorAll("[data-lang-es]").forEach((n) => { n.hidden = en; });
  document.querySelectorAll("[data-lang-en]").forEach((n) => { n.hidden = !en; });
  // textos fijos cortos: el ingles viaja en data-en y el español se guarda al primer cambio
  document.querySelectorAll("[data-en]").forEach((n) => {
    if (n.dataset.es === undefined) n.dataset.es = n.innerHTML;
    n.innerHTML = en ? n.dataset.en : n.dataset.es;
  });
  document.querySelectorAll("[data-idioma]").forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.idioma === idiomaActual)));
  // lo que ya se dibujo se vuelve a dibujar en el idioma nuevo
  cargados.clear();
  const panel = document.body.dataset.panel;
  if (panel && CARGAS[panel]) { cargados.add(panel); CARGAS[panel](); }
  try { localStorage.setItem("integridad.idioma_manual", idiomaActual); } catch (_) { /* modo privado */ }
}

// ─── navegacion ───────────────────────────────────────────────────────────
const CARGAS = { resumen: cargarResumen, procesos: cargarProcesos, organismos: cargarOrganismos,
  proveedores: cargarProveedores, benford: cargarBenford, grafos: cargarGrafos, metodologia: cargarMetodologia,
  calidad: cargarCalidad, fuentes: cargarFuentes, manual: null, acerca: null };
const cargados = new Set();

function mostrar(panel) {
  if (!(panel in CARGAS)) panel = "resumen";
  document.body.dataset.panel = panel;
  document.querySelectorAll("section.panel").forEach((s) => s.classList.toggle("active", s.id === "panel-" + panel));
  document.querySelectorAll(".sidebar a").forEach((a) => a.classList.toggle("active", a.dataset.panel === panel));
  $("#sidebar").classList.remove("abierto");
  if (CARGAS[panel] && !cargados.has(panel)) { cargados.add(panel); CARGAS[panel](); }
  if (panel === "procesos" || panel === "organismos") llenarEjercicios();
  window.scrollTo(0, 0);
}

document.addEventListener("DOMContentLoaded", () => {
  $("#form-procesos").addEventListener("submit", (e) => { e.preventDefault(); cargarProcesos(); });
  $("#form-organismos").addEventListener("submit", (e) => { e.preventDefault(); cargarOrganismos(); });
  $("#form-red").addEventListener("submit", (e) => {
    e.preventDefault();
    // CUIT de 11 digitos: solo digitos, como la clave del servidor. Otros
    // formatos (proveedores del exterior, documentos) quedan como vienen en
    // COMPR.AR, guiones incluidos: se buscan tal cual se escribieron.
    const f = e.target, crudo = f.cuit.value.trim(), digitos = crudo.replace(/\D/g, "");
    const saf = f.saf.value.trim(), cuit = digitos.length === 11 ? digitos : crudo;
    red.historial = [];
    cargarRed({ saf, cuit, limit: f.limit.value },
      saf || cuit ? { es: `Red ${saf ? "del SAF " + saf : ""}${saf && cuit ? " y " : ""}${cuit ? "del CUIT " + cuit : ""}`,
          en: `Network of ${saf ? "SAF " + saf : ""}${saf && cuit ? " and " : ""}${cuit ? "tax ID " + cuit : ""}` }
        : { es: `Las ${f.limit.value} relaciones de mayor monto`, en: `The ${f.limit.value} largest relationships by amount` });
  });
  $("#menu-btn").addEventListener("click", () => $("#sidebar").classList.toggle("abierto"));
  // cada pestaña del menu toma su color (integridad.css)
  document.querySelectorAll(".sidebar a").forEach((a) => a.setAttribute("data-panel", a.dataset.panel));
  document.querySelectorAll("[data-idioma]").forEach((b) =>
    b.addEventListener("click", () => cambiarIdioma(b.dataset.idioma)));
  let idioma = null;
  try { idioma = localStorage.getItem("integridad.idioma_manual"); } catch (_) { /* modo privado */ }
  // el ?lang= de la direccion manda sobre lo guardado y sobre el idioma del navegador
  const pedido = new URLSearchParams(location.search).get("lang");
  if (pedido === "es" || pedido === "en") idioma = pedido;
  cambiarIdioma(idioma || ((navigator.language || "es").startsWith("es") ? "es" : "en"));
  window.addEventListener("hashchange", () => mostrar(location.hash.slice(1)));
  mostrar(location.hash.slice(1) || "resumen");
});
