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
const COLORES = { cyan: "#06b6d4", azul: "#3b82f6", rojo: "#ef4444", ambar: "#f59e0b", verde: "#10b981",
  texto: "#94a3b8", grilla: "#1e2d4a" };

// ─── utilidades ───────────────────────────────────────────────────────────
const $ = (sel, raiz = document) => raiz.querySelector(sel);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nf = new Intl.NumberFormat("es-AR");
const num = (v, dec = 0) => (v === null || v === undefined || Number.isNaN(v)) ? "—"
  : new Intl.NumberFormat("es-AR", { minimumFractionDigits: dec, maximumFractionDigits: dec }).format(v);
function pesos(v) {
  if (v === null || v === undefined) return "—";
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

function cargando(el, msg = "Cargando…") {
  el.innerHTML = `<div class="estado"><span class="spinner"></span>${esc(msg)}</div>`;
}
function error(el, err, reintentar) {
  // fetch rechaza con TypeError cuando no hay conexion con el servidor
  const motivo = err instanceof TypeError ? "sin conexión con el servidor" : (err.message || err);
  el.innerHTML = `<div class="estado error">No se pudieron cargar los datos (${esc(motivo)}).
    <br><button class="primario" type="button" style="margin-top:10px">Reintentar</button></div>`;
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
    score(fila[k], `${i.n}. ${i.nombre}`)).join("") + `</div>`;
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
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    const r = await resumen();
    if (!r.procesos) { el.innerHTML = vacio("Todavía no hay procesos evaluados."); return; }
    const rojas = r.banderas_rojas_por_indicador;
    el.innerHTML = `
      <div class="kpis">
        <div class="card kpi"><div class="valor">${num(r.procesos)}</div>
          <div class="etiqueta">procesos evaluados</div>
          <div class="detalle">${esc(r.por_ejercicio[0]?.ejercicio)}–${esc(r.por_ejercicio.at(-1)?.ejercicio)}</div></div>
        <div class="card kpi"><div class="valor">${num(r.indice_promedio, 1)}</div>
          <div class="etiqueta">índice de integridad promedio</div><div class="detalle">0 a 100, 100 = sin señales</div></div>
        <div class="card kpi"><div class="valor">${num(r.pct_con_bandera_roja, 1)}%</div>
          <div class="etiqueta">procesos con al menos una bandera roja</div>
          <div class="detalle">señales para revisar, no pruebas</div></div>
        <div class="card kpi"><div class="valor">6 <span style="font-size:1rem;color:var(--text-muted)">/ 11</span></div>
          <div class="etiqueta">indicadores de D2.2 calculables</div>
          <div class="detalle">faltan datos de ofertas y domicilios</div></div>
      </div>
      <div class="charts">
        <div class="card"><h3>Índice promedio y procesos por ejercicio</h3><div class="chart-box"><canvas id="g-ejercicio"></canvas></div></div>
        <div class="card"><h3>Distribución del índice de integridad</h3><div class="chart-box"><canvas id="g-distribucion"></canvas></div></div>
        <div class="card"><h3>Procesos con bandera roja, por indicador</h3><div class="chart-box"><canvas id="g-rojas"></canvas></div></div>
      </div>
      <p class="nota">2016 es el año de puesta en marcha de COMPR.AR y el último ejercicio está incompleto: la ONC
        actualiza los datos cada seis meses.</p>`;
    grafico("g-ejercicio", {
      data: {
        labels: r.por_ejercicio.map((e) => e.ejercicio),
        datasets: [
          { type: "line", label: "Índice promedio", data: r.por_ejercicio.map((e) => e.indice_promedio),
            borderColor: COLORES.cyan, backgroundColor: COLORES.cyan, yAxisID: "y", tension: 0.3 },
          { type: "bar", label: "Procesos", data: r.por_ejercicio.map((e) => e.procesos),
            backgroundColor: "rgba(59,130,246,0.35)", yAxisID: "y2" },
        ],
      },
      options: { maintainAspectRatio: false, scales: { ...ejes({ min: 60, max: 100, title: { display: true, text: "índice" } }),
        y2: { position: "right", grid: { display: false }, title: { display: true, text: "procesos" } } } },
    });
    grafico("g-distribucion", {
      type: "bar",
      data: { labels: r.distribucion_indice.map((t) => `${t.desde}–${t.hasta}`),
        datasets: [{ label: "Procesos", data: r.distribucion_indice.map((t) => t.procesos),
          backgroundColor: r.distribucion_indice.map((t) => t.hasta <= 30 ? COLORES.rojo : t.hasta <= 70 ? COLORES.ambar : COLORES.verde) }] },
      options: { maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: ejes() },
    });
    const claves = Object.keys(INDICADORES);
    grafico("g-rojas", {
      type: "bar",
      data: { labels: claves.map((k) => `${INDICADORES[k].n}. ${INDICADORES[k].etiqueta || INDICADORES[k].nombre}`),
        datasets: [{ label: "Procesos con bandera roja", data: claves.map((k) => rojas[k]), backgroundColor: COLORES.rojo }] },
      options: { indexAxis: "y", maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: ejes() },
    });
    llenarEjercicios();
  } catch (e) { error(el, e, cargarResumen); }
}

async function cargarProcesos() {
  const el = $("#procesos-contenido");
  const params = new URLSearchParams(new FormData($("#form-procesos")));
  for (const [k, v] of [...params]) if (!v) params.delete(k);
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    const filas = await api("/api/onc/procesos?" + params);
    if (!filas.length) { el.innerHTML = vacio("Ningún proceso cumple esos filtros."); return; }
    el.innerHTML = tabla([
      { k: "numero_procedimiento", t: "Proceso", f: (v, f) => `<span class="mono">${esc(v)}</span><br><span class="nota">${esc(f.ejercicio)}</span>` },
      { k: "saf", t: "Organismo", f: (v, f) => `${esc(v)}<span class="nota recorte" title="${esc(f.uoc)}">${esc(f.uoc)}</span>` },
      { k: "tipo_procedimiento", t: "Tipo", f: (v, f) => `${esc(v)}${f.apartado_directa ? `<br><span class="nota">${esc(f.apartado_directa)}</span>` : ""}` },
      { k: "objeto", t: "Objeto", cls: "texto", f: (v) => { const s = String(v ?? ""); return `<span title="${esc(s)}">${esc(s.length > 120 ? s.slice(0, 120) + "…" : s)}</span>`; } },
      { k: "monto_adjudicado_ars", t: "Adjudicado", cls: "num", f: pesos },
      { k: "indice_integridad", t: "Índice", cls: "num", f: (v) => score(v, "Índice de integridad") },
      { k: "_ind", t: "Indicadores 3·4·5·7·8·9", f: (_, f) => chipsIndicadores(f) },
    ], filas) + `<p class="nota">${num(filas.length)} procesos. Pasá el cursor sobre cada puntaje para ver qué indicador es;
      «—» = no calculable para ese proceso.</p>`;
  } catch (e) { error(el, e, cargarProcesos); }
}

async function cargarOrganismos() {
  const el = $("#organismos-contenido");
  const params = new URLSearchParams(new FormData($("#form-organismos")));
  for (const [k, v] of [...params]) if (!v) params.delete(k);
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    const filas = await api("/api/onc/organismos?" + params);
    if (!filas.length) { el.innerHTML = vacio("Ningún organismo alcanza el mínimo de procesos."); return; }
    el.innerHTML = tabla([
      { k: "saf", t: "Organismo (SAF)" },
      { k: "procesos", t: "Procesos", cls: "num", f: (v) => num(v) },
      { k: "indice_integridad", t: "Índice", cls: "num", f: (v) => score(v) },
      ...Object.entries(INDICADORES).map(([k, i]) => ({ k, t: `${i.n}. ${i.corto}`, cls: "num", f: (v) => score(v, i.nombre) })),
      { k: "pct_procesos_con_alguna_bandera_roja", t: "% con bandera roja", cls: "num", f: (v) => num(v, 1) + "%" },
    ], filas);
  } catch (e) { error(el, e, cargarOrganismos); }
}

async function cargarProveedores() {
  const el = $("#proveedores-contenido");
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    const filas = await api("/api/onc/proveedores?limit=300");
    if (!filas.length) { el.innerHTML = vacio("No hay proveedores con suficientes procesos."); return; }
    el.innerHTML = tabla([
      { k: "proveedor", t: "Proveedor" },
      { k: "cuit", t: "CUIT", cls: "mono" },
      { k: "procesos", t: "Procesos", cls: "num", f: (v) => num(v) },
      { k: "rubros_distintos", t: "Rubros distintos", cls: "num", f: (v) => num(v) },
      { k: "rubros_por_proceso", t: "Rubros por proceso", cls: "num", f: (v) => num(v, 2) },
      { k: "ind_mercados_distintos", t: "Puntaje (9)", cls: "num", f: (v) => score(v) },
    ], filas) + `<p class="nota">Los rubros son los del proceso, no los de cada renglón: es una aproximación.</p>`;
  } catch (e) { error(el, e, cargarProveedores); }
}

async function cargarBenford() {
  const el = $("#benford-contenido");
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    const filas = await api("/api/onc/benford");
    if (!filas.length) { el.innerHTML = vacio("Ninguna unidad compradora tiene montos suficientes."); return; }
    const conAlerta = filas.filter((f) => f.ind_benford < 100);
    el.innerHTML = `<p class="nota" style="margin-bottom:10px">${num(filas.length)} unidades compradoras con 30 montos o más;
        ${num(conAlerta.length)} con alerta. Se muestran primero las de mayor desvío.</p>` + tabla([
      { k: "saf", t: "Organismo (SAF)" },
      { k: "nro_uoc", t: "UOC", cls: "mono" },
      { k: "montos_analizados", t: "Montos", cls: "num", f: (v) => num(v) },
      { k: "chi_cuadrado", t: "Chi²", cls: "num", f: (v) => num(v, 1) },
      { k: "mad", t: "MAD", cls: "num", f: (v) => num(v, 4) },
      { k: "conformidad_nigrini", t: "Conformidad (Nigrini)" },
      { k: "ind_benford", t: "Puntaje (7)", cls: "num", f: (v) => score(v) },
    ], filas.slice(0, 300));
  } catch (e) { error(el, e, cargarBenford); }
}

async function cargarMetodologia() {
  const el = $("#metodologia-contenido");
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    const m = await api("/api/onc/metodologia");
    const disp = m.disponibilidad_por_indicador_pct;
    const motivo = Object.fromEntries(Object.entries(m.no_disponibles).map(([k, v]) => [parseInt(k, 10), v]));
    const porNumero = Object.fromEntries(Object.entries(INDICADORES).map(([k, i]) => [i.n, k]));
    const filas = TODOS_D22.map(([n, nombre]) => {
      const clave = porNumero[n];
      return { n, nombre, estado: clave ? "si" : n === 2 ? "na" : "no",
        detalle: clave ? `Calculado en el ${num(disp[clave], 1)}% de los procesos` : (motivo[n] || "") };
    });
    const alc = m.alcance;
    const vm = m.variables_minimas;
    el.innerHTML = `
      <h3>Los 11 indicadores de D2.2</h3>
      ${tabla([
        { k: "n", t: "#", cls: "num" },
        { k: "nombre", t: "Indicador" },
        { k: "estado", t: "Estado", f: (v) => ({ si: `<span class="tag si">calculado</span>`,
          na: `<span class="tag parcial">no aplica</span>`, no: `<span class="tag no">sin datos</span>` }[v]) },
        { k: "detalle", t: "Detalle", cls: "texto" },
      ], filas)}
      <h3>Escala e índice</h3>
      <div class="prosa"><p>${esc(m.escala)}</p>
        <p><strong>Días hábiles:</strong> ${esc(m.dias_habiles.criterio)}.</p>
        <p><strong>Monedas:</strong> ${esc(m.monedas.criterio)}</p>
        <p><strong>Plazos y mercados distintos</strong> se puntúan por cuantiles dentro de cada tipo de procedimiento
          (los umbrales salen de los datos, como en opentender). Empates: ${esc(m.parametros.empates_en_el_corte)}.</p></div>
      <h3>Alcance de los datos</h3>
      <div class="grid2">
        <div class="card"><strong>Cubre</strong><p class="prosa">${esc(alc.cubre)}.</p>
          <p class="nota">${esc(alc.periodo.nota)}.</p></div>
        <div class="card"><strong>No cubre</strong><ul class="prosa" style="padding-left:18px">${alc.no_cubre.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
        <div class="card"><strong>Etapas del ciclo de compra</strong><ul class="prosa" style="padding-left:18px">
          ${["llamado", "adjudicacion", "ejecucion"].filter((k) => k in alc.ciclo_de_compra).map((k) =>
            `<li><strong>${esc({ llamado: "Llamado", adjudicacion: "Adjudicación", ejecucion: "Ejecución" }[k])}:</strong> ${esc(alc.ciclo_de_compra[k])}</li>`).join("")}</ul></div>
      </div>
      <h3>Variables mínimas de D2.2 (Apéndice 1)</h3>
      <p class="nota" style="margin-bottom:10px">Disponibles: ${vm.resumen.si} · parciales: ${vm.resumen.parcial} ·
        ausentes: ${vm.resumen.no}, de ${vm.variables.length}.</p>
      ${tabla([
        { k: "grupo", t: "Grupo" },
        { k: "variable", t: "Variable" },
        { k: "disponible", t: "En COMPR.AR", f: (v) => `<span class="tag ${esc(v)}">${esc(v)}</span>` },
        { k: "columna_compr_ar", t: "Columna", cls: "mono" },
        { k: "nota", t: "Nota", cls: "texto" },
      ], vm.variables)}
      <details><summary>Umbrales calculados y parámetros (JSON)</summary>
        <pre class="nota" style="white-space:pre-wrap">${esc(JSON.stringify({ umbrales: m.umbrales_calculados, parametros: m.parametros }, null, 2))}</pre></details>`;
  } catch (e) { error(el, e, cargarMetodologia); }
}

async function cargarCalidad() {
  const el = $("#calidad-contenido");
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    const [c, v] = await Promise.all([api("/api/onc/calidad"), api("/api/onc/validacion")]);
    const errores = [
      ["Duplicación", "Adjudicaciones idénticas en todas las columnas", c.duplicacion.adjudicaciones_filas_identicas, c.duplicacion.tratamiento],
      ["Contradicción", "Apertura anterior a la publicación", c.contradiccion.apertura_antes_de_publicacion, c.contradiccion.tratamiento],
      ["Contradicción", "Adjudicación anterior a la apertura", c.contradiccion.adjudicacion_antes_de_apertura, c.contradiccion.tratamiento],
      ["Formato", "CUIT con el dígito verificador repetido", c.formato.cuit_dv_repetido_corregido, c.formato.tratamiento],
      ["Formato", "CUIT de otro formato (exterior, documentos)", c.formato.cuit_otro_formato, "se usan tal cual como clave"],
      ["Atípico", "Adjudicaciones con monto ≤ 0", c.atipicos.adjudicaciones_monto_no_positivo, c.atipicos.tratamiento],
      ["Referencial", "Adjudicaciones sin convocatoria", c.integridad_referencial.adjudicaciones_sin_convocatoria, "quedan fuera de los indicadores por proceso"],
      ["Alcance", "Adjudicaciones de ventas del Estado", c.integridad_referencial.adjudicaciones_de_ventas_del_estado_excluidas, "excluidas a propósito"],
    ].map(([tipo, detalle, cantidad, tratamiento]) => ({ tipo, detalle, cantidad, tratamiento }));
    const faltantes = Object.entries(c.faltantes).flatMap(([tabla_, vars]) =>
      Object.entries(vars).map(([variable, i]) => ({ tabla: tabla_, variable, ...i })));
    const peor = faltantes.reduce((a, b) => (b.pct_faltante > a.pct_faltante ? b : a), faltantes[0]);
    const maxR = Math.max(...v.pares.map((p) => Math.abs(p.spearman)));
    el.innerHTML = `
      <div class="kpis">
        <div class="card kpi"><div class="valor">${num(c.filas.convocatorias_compra)}</div><div class="etiqueta">convocatorias de compra</div></div>
        <div class="card kpi"><div class="valor">${num(c.filas.adjudicaciones_compra)}</div><div class="etiqueta">filas de adjudicación</div></div>
        <div class="card kpi"><div class="valor">${num(peor.pct_faltante, 1)}%</div>
          <div class="etiqueta">mayor tasa de faltantes</div><div class="detalle">${esc(peor.variable)} · D2.2 acepta menos de 10%</div></div>
        <div class="card kpi"><div class="valor">${num(maxR, 2)}</div>
          <div class="etiqueta">mayor correlación entre indicadores</div><div class="detalle">colineal desde 0,9</div></div>
      </div>
      <h3>Errores en los datos (Apéndice 2 de D2.2) y qué se hace con cada uno</h3>
      ${tabla([
        { k: "tipo", t: "Tipo" }, { k: "detalle", t: "Detalle" },
        { k: "cantidad", t: "Cantidad", cls: "num", f: (x) => num(x) }, { k: "tratamiento", t: "Tratamiento", cls: "texto" },
      ], errores)}
      <h3>Validación de los indicadores (D2.2, 6.4 y 6.7)</h3>
      <p class="prosa">${esc(v.criterio)} ${v.pares_con_alerta.length ? "" : "Ningún par de indicadores está colineal: cada uno aporta información propia al índice."}</p>
      ${tabla([
        { k: "k", t: "Indicador", f: (k) => `${INDICADORES[k].n}. ${esc(INDICADORES[k].nombre)}` },
        { k: "procesos_con_valor", t: "Procesos", cls: "num", f: (x) => num(x) },
        { k: "media", t: "Media", cls: "num", f: (x) => num(x, 1) },
        { k: "pct_bandera_roja", t: "% bandera roja", cls: "num", f: (x) => num(x, 2) + "%" },
        { k: "alerta", t: "Observación", cls: "texto", f: (x, f) => x ? `${esc(x)}${f.explicacion ? `<details><summary>por qué</summary>${esc(f.explicacion)}</details>` : ""}` : "—" },
      ], Object.entries(v.por_indicador).map(([k, i]) => ({ k, ...i })).sort((a, b) => INDICADORES[a.k].n - INDICADORES[b.k].n))}
      <details><summary>Faltantes por variable</summary>${tabla([
        { k: "tabla", t: "Tabla" }, { k: "variable", t: "Variable", cls: "mono" },
        { k: "pct_faltante", t: "% faltante", cls: "num", f: (x) => num(x, 2) + "%" },
        { k: "aceptable", t: "< 10%", f: (x) => x ? `<span class="tag si">sí</span>` : `<span class="tag no">no</span>` },
      ], faltantes)}</details>`;
  } catch (e) { error(el, e, cargarCalidad); }
}

async function cargarFuentes() {
  const el = $("#fuentes-contenido");
  cargando(el);
  try {
    const a = await api("/api/accesibilidad");
    const claseNivel = { ESTRUCTURADO: "si", SEMI_ESTRUCTURADO: "parcial" };
    const siNo = (x) => x === true ? "sí" : x === false ? "no" : esc(x);
    el.innerHTML = `<p class="prosa">${esc(a.criterio)}</p>
      <div class="grid2" style="margin-top:14px">` + Object.entries(a.fichas).map(([fuente, f]) => `
        <div class="card">
          <div style="display:flex;justify-content:space-between;gap:8px;align-items:baseline">
            <strong>${esc(fuente)}</strong><span class="tag ${claseNivel[f.nivel] || "no"}">${esc(f.nivel.replaceAll("_", " ").toLowerCase())}</span></div>
          <p class="nota">${esc(f.formato)}</p>
          <p class="prosa" style="font-size:0.85rem;margin-top:8px">${esc(f.justificacion)}</p>
          <details><summary>Campos técnicos</summary><ul class="nota" style="padding-left:18px">
            <li>Autenticación: ${siNo(f.requiere_autenticacion)}</li>
            <li>User-Agent especial: ${siNo(f.requiere_user_agent_no_estandar)}</li>
            <li>Documentada: ${siNo(f.documentada_publicamente)}</li>
            <li>Estable entre consultas: ${siNo(f.estable_entre_requests)}</li>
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
  if (claves.length < 2) { el.innerHTML = vacio("No hay indicadores suficientes para armar la red."); return; }
  const W = 640, H = 440, cx = W / 2, cy = H / 2, R = 160;
  const pos = Object.fromEntries(claves.map((k, i) => {
    const a = -Math.PI / 2 + (2 * Math.PI * i) / claves.length;
    return [k, { x: cx + R * Math.cos(a), y: cy + R * Math.sin(a), a }];
  }));
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "grafo", role: "img",
    "aria-label": "Red de correlaciones de Spearman entre los indicadores" });
  const pares = (v.pares || []).filter((p) => pos[p.indicador_a] && pos[p.indicador_b] && Math.abs(p.spearman) >= 0.05)
    .sort((a, b) => Math.abs(a.spearman) - Math.abs(b.spearman));
  for (const p of pares) {
    const a = pos[p.indicador_a], b = pos[p.indicador_b], r = p.spearman;
    const color = Math.abs(r) >= 0.9 ? COLORES.rojo : r >= 0 ? COLORES.azul : COLORES.ambar;
    const nombre = (k) => `${INDICADORES[k].n}. ${INDICADORES[k].etiqueta || INDICADORES[k].nombre}`;
    svg.appendChild(svgEl("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y, stroke: color,
      "stroke-width": (1 + 11 * Math.abs(r)).toFixed(1), "stroke-opacity": (0.35 + 0.6 * Math.abs(r)).toFixed(2),
      "stroke-linecap": "round", class: "arista" },
      `${nombre(p.indicador_a)} ↔ ${nombre(p.indicador_b)}\nSpearman r = ${num(r, 3)} · ${num(p.procesos)} procesos`));
    // la etiqueta del valor solo en las aristas que se notan
    if (Math.abs(r) >= 0.2) {
      const t = svgEl("text", { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 - 4, class: "valor-arista", "text-anchor": "middle" });
      t.textContent = num(r, 2);
      svg.appendChild(t);
    }
  }
  const pcts = claves.map((k) => v.por_indicador[k].pct_bandera_roja ?? 0);
  const maxPct = Math.max(...pcts, 1);
  claves.forEach((k) => {
    const { x, y, a } = pos[k], ind = INDICADORES[k], d = v.por_indicador[k];
    const radio = 16 + 22 * Math.sqrt((d.pct_bandera_roja ?? 0) / maxPct);
    const g = svgEl("g", { class: "nodo" }, `${ind.n}. ${ind.nombre}\n% con bandera roja: ${num(d.pct_bandera_roja, 2)}%\n` +
      `media: ${num(d.media, 1)} · ${num(d.procesos_con_valor)} procesos`);
    g.appendChild(svgEl("circle", { cx: x, cy: y, r: radio.toFixed(1), fill: COLORES.grilla,
      stroke: d.pct_bandera_roja > 0 ? COLORES.rojo : COLORES.cyan, "stroke-width": 2 }));
    const n = svgEl("text", { x, y: y + 5, "text-anchor": "middle", class: "num-nodo" });
    n.textContent = ind.n;
    g.appendChild(n);
    const ex = x + (radio + 10) * Math.cos(a), ey = y + (radio + 10) * Math.sin(a);
    const ancla = Math.abs(Math.cos(a)) < 0.3 ? "middle" : Math.cos(a) > 0 ? "start" : "end";
    const et = svgEl("text", { x: ex, y: ey + (Math.sin(a) > 0.3 ? 12 : Math.sin(a) < -0.3 ? -4 : 4),
      "text-anchor": ancla, class: "etiqueta-nodo" });
    et.textContent = ind.etiqueta || ind.nombre;
    g.appendChild(et);
    svg.appendChild(g);
  });
  el.innerHTML = "";
  el.appendChild(svg);
  const alerta = v.pares_con_alerta?.length;
  el.insertAdjacentHTML("beforeend", `<p class="nota">${alerta
    ? `${num(alerta)} par(es) colineales: esos indicadores miden casi lo mismo.`
    : "Ningún par llega a |r| ≥ 0,9: cada indicador aporta información propia al índice."}</p>
    <details><summary>Tabla de correlaciones</summary>${tabla([
      { k: "indicador_a", t: "Indicador A", f: (k) => `${INDICADORES[k]?.n}. ${esc(INDICADORES[k]?.nombre ?? k)}` },
      { k: "indicador_b", t: "Indicador B", f: (k) => `${INDICADORES[k]?.n}. ${esc(INDICADORES[k]?.nombre ?? k)}` },
      { k: "spearman", t: "Spearman", cls: "num", f: (x) => num(x, 3) },
      { k: "procesos", t: "Procesos", cls: "num", f: (x) => num(x) },
    ], [...(v.pares || [])].sort((a, b) => Math.abs(b.spearman) - Math.abs(a.spearman)))}</details>`);
}

/** Flujo de datos: grafo dirigido en columnas fuente -> dato -> indicador -> indice. */
const FLUJO = {
  columnas: [
    [["conv", "Convocatorias COMPR.AR", "fuente"], ["adj", "Adjudicaciones COMPR.AR", "fuente"],
      ["bcra", "Tipo de cambio BCRA", "ref"], ["fer", "Feriados nacionales", "ref"]],
    [["tipo", "Tipo de procedimiento", "dato"], ["fechas", "Fechas (publ., apertura, adj.)", "dato"],
      ["montos", "Montos en pesos", "dato"], ["prov", "Proveedor (CUIT) y rubro", "dato"]],
    Object.entries(INDICADORES).map(([k, i]) => [k, `${i.n}. ${i.etiqueta || i.nombre}`, "ind"]),
    [["indice", "Índice de integridad", "fin"], ["banderas", "Banderas rojas (< 25)", "fin"]],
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
    "aria-label": "Flujo de datos desde las fuentes hasta el índice de integridad" });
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
  FLUJO.columnas.flat().forEach(([id, texto, tipo]) => {
    const p = pos[id], [color, guiones] = estilo[tipo];
    const g = svgEl("g", { class: "nodo" }, texto);
    g.appendChild(svgEl("rect", { x: p.x, y: p.y, width: p.w, height: altoNodo, rx: 7, fill: "#131d35",
      stroke: color, "stroke-width": 1.5, "stroke-dasharray": guiones }));
    const t = svgEl("text", { x: p.x + p.w / 2, y: p.y + altoNodo / 2 + 4, "text-anchor": "middle", class: "etiqueta-flujo" });
    t.textContent = texto.length > 30 ? texto.slice(0, 29) + "…" : texto;
    g.appendChild(t);
    svg.appendChild(g);
  });
  el.innerHTML = "";
  el.appendChild(svg);
}

/** Layout de fuerzas determinista (sin librerias): repulsion entre todos los
    nodos, resorte en cada arista y gravedad al centro. Mismas posiciones
    iniciales cada vez, asi el mismo grafo siempre se dibuja igual. */
function layoutFuerzas(nodos, aristas, W, H) {
  const n = nodos.length, idx = new Map(nodos.map((d, i) => [d.id, i]));
  const ang = Math.PI * (3 - Math.sqrt(5));  // espiral de Fibonacci
  nodos.forEach((d, i) => { const r = 12 * Math.sqrt(i + 0.5); d.x = W / 2 + r * Math.cos(i * ang); d.y = H / 2 + r * Math.sin(i * ang); });
  const pares = aristas.map((a) => [idx.get(a.origen), idx.get(a.destino)]);
  const largo = Math.max(45, Math.min(150, 1300 / Math.sqrt(n)));
  for (let it = 0, t = 1; it < 320; it++, t *= 0.988) {
    const dx = new Float64Array(n), dy = new Float64Array(n);
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      let x = nodos[i].x - nodos[j].x, y = nodos[i].y - nodos[j].y;
      const d2 = Math.max(x * x + y * y, 1), f = (largo * largo) / d2;
      x *= f; y *= f; dx[i] += x; dy[i] += y; dx[j] -= x; dy[j] -= y;
    }
    for (const [i, j] of pares) {
      const x = nodos[j].x - nodos[i].x, y = nodos[j].y - nodos[i].y, d = Math.sqrt(x * x + y * y) || 1;
      const f = (d - largo) / d * 0.5;
      dx[i] += x * f; dy[i] += y * f; dx[j] -= x * f; dy[j] -= y * f;
    }
    for (let i = 0; i < n; i++) {
      dx[i] += (W / 2 - nodos[i].x) * 0.01; dy[i] += (H / 2 - nodos[i].y) * 0.01;
      const m = Math.sqrt(dx[i] * dx[i] + dy[i] * dy[i]) || 1, paso = Math.min(m, 30 * t);
      nodos[i].x += dx[i] / m * paso; nodos[i].y += dy[i] / m * paso;
    }
  }
  // encuadrar en el lienzo
  const xs = nodos.map((d) => d.x), ys = nodos.map((d) => d.y), M = 60;
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const k = Math.min((W - 2 * M) / Math.max(x1 - x0, 1), (H - 2 * M) / Math.max(y1 - y0, 1), 1.6);
  nodos.forEach((d) => { d.x = W / 2 + (d.x - (x0 + x1) / 2) * k; d.y = H / 2 + (d.y - (y0 + y1) / 2) * k; });
}

const nombreCorto = (s, max = 34) => { s = String(s ?? "").replace(/^\d+\s*-\s*/, ""); return s.length > max ? s.slice(0, max - 1) + "…" : s; };
const colorRojas = (pct) => pct >= 75 ? COLORES.rojo : pct >= 25 ? COLORES.ambar : "#64748b";

function dibujarRed(el, g, alClic) {
  const { nodos, aristas } = g;
  if (!aristas.length) { el.innerHTML = vacio("No hay adjudicaciones para ese filtro."); return; }
  const W = 900, H = Math.min(760, 420 + 2 * nodos.length);
  layoutFuerzas(nodos, aristas, W, H);
  const porId = new Map(nodos.map((d) => [d.id, d]));
  const maxMontoA = Math.max(...aristas.map((a) => a.monto_ars || 0), 1);
  const maxMontoN = Math.max(...nodos.map((d) => d.monto_ars || 0), 1);
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "grafo red", role: "img",
    "aria-label": `Red de ${nodos.length} nodos y ${aristas.length} aristas entre organismos y proveedores` });
  for (const a of aristas) {
    const s = porId.get(a.origen), p = porId.get(a.destino);
    svg.appendChild(svgEl("line", { x1: s.x, y1: s.y, x2: p.x, y2: p.y, stroke: colorRojas(a.pct_bandera_roja),
      "stroke-width": (0.8 + 9 * Math.sqrt((a.monto_ars || 0) / maxMontoA)).toFixed(1), "stroke-opacity": 0.6,
      "stroke-linecap": "round", class: "arista" },
      `${nombreCorto(s.nombre, 60)} → ${p.nombre}\n${num(a.procesos)} procesos · ${pesos(a.monto_ars)}` +
      `\n${num(a.pct_gasto_saf, 1)}% del gasto del organismo · ${num(a.pct_bandera_roja, 1)}% con bandera roja` +
      `\níndice promedio ${num(a.indice_promedio, 1)}`));
  }
  // etiquetas de mayor a menor monto (organismos primero); se omite la que
  // pisaria a otra ya puesta: el nombre completo queda en el tooltip
  const puestas = [];
  const conEtiqueta = new Set();
  for (const d of [...nodos].sort((a, b) => (a.tipo === b.tipo ? 0 : a.tipo === "organismo" ? -1 : 1)
      || b.monto_ars - a.monto_ars)) {
    const r = 5 + 17 * Math.sqrt((d.monto_ars || 0) / maxMontoN);
    const ancho = (d.tipo === "organismo" ? 6.6 : 5.8) * nombreCorto(d.nombre, d.tipo === "organismo" ? 30 : 24).length;
    const caja = { x0: d.x - ancho / 2, x1: d.x + ancho / 2, y0: d.y - r - 16, y1: d.y - r - 2 };
    if (puestas.some((c) => c.x0 < caja.x1 && caja.x0 < c.x1 && c.y0 < caja.y1 && caja.y0 < c.y1)) continue;
    if (d.tipo === "proveedor" && conEtiqueta.size >= 40) continue;
    puestas.push(caja);
    conEtiqueta.add(d.id);
  }
  for (const d of nodos) {
    const r = 5 + 17 * Math.sqrt((d.monto_ars || 0) / maxMontoN);
    const roja9 = d.tipo === "proveedor" && d.ind_mercados_distintos !== null && d.ind_mercados_distintos !== undefined
      && d.ind_mercados_distintos < 25;
    const gN = svgEl("g", { class: "nodo clic", tabindex: 0, role: "button" },
      `${d.nombre}\n${d.tipo === "organismo" ? "SAF " : "CUIT "}${d.clave}\n${num(d.procesos)} procesos · ${pesos(d.monto_ars)}` +
      `\n${num(d.grado)} ${d.tipo === "organismo" ? "proveedores" : "organismos"} en este grafo` +
      (d.tipo === "proveedor" ? `\nmercados distintos (9): ${d.ind_mercados_distintos ?? "—"}` : "") + "\nclic: ver su red");
    gN.appendChild(d.tipo === "organismo"
      ? svgEl("rect", { x: d.x - r, y: d.y - r, width: 2 * r, height: 2 * r, rx: 3, fill: COLORES.azul, "fill-opacity": 0.85,
          stroke: "#bfdbfe", "stroke-width": 1 })
      : svgEl("circle", { cx: d.x, cy: d.y, r, fill: COLORES.cyan, "fill-opacity": 0.8,
          stroke: roja9 ? COLORES.rojo : "#0e7490", "stroke-width": roja9 ? 3 : 1 }));
    if (conEtiqueta.has(d.id)) {
      const t = svgEl("text", { x: d.x, y: d.y - r - 4, "text-anchor": "middle", class: "etiqueta-red" + (d.tipo === "organismo" ? " org" : "") });
      t.textContent = nombreCorto(d.nombre, d.tipo === "organismo" ? 30 : 24);
      gN.appendChild(t);
    }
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
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    const g = await api("/api/onc/red?" + q);
    if (pedido !== red.pedido) return;
    const atras = red.historial.length > 1 ? `<button type="button" class="secundario" id="red-atras">← volver</button>` : "";
    el.innerHTML = `<div class="red-cabecera">${atras}<strong>${esc(titulo)}</strong>
      <span class="nota">${num(g.nodos.length)} nodos · ${num(g.aristas.length)} aristas</span></div><div class="red-lienzo"></div>`;
    $("#red-atras", el)?.addEventListener("click", () => {
      red.historial.pop();
      const prev = red.historial[red.historial.length - 1];
      cargarRed(prev.params, prev.titulo, false);
    });
    dibujarRed($(".red-lienzo", el), g, (d) => d.tipo === "organismo"
      ? cargarRed({ saf: d.clave, limit: 40 }, `Red del organismo ${nombreCorto(d.nombre, 60)}`)
      : cargarRed({ cuit: d.clave, limit: 300 }, `Red del proveedor ${d.nombre}`));
    if (g.aristas.length) {
      el.insertAdjacentHTML("beforeend", `<details><summary>Tabla de aristas</summary>${tabla([
        { k: "origen", t: "Organismo", f: (v) => esc(nombreCorto(g.nodos.find((n) => n.id === v)?.nombre, 60)) },
        { k: "destino", t: "Proveedor", f: (v) => esc(g.nodos.find((n) => n.id === v)?.nombre) },
        { k: "procesos", t: "Procesos", cls: "num", f: (x) => num(x) },
        { k: "monto_ars", t: "Monto", cls: "num", f: pesos },
        { k: "pct_gasto_saf", t: "% del gasto del SAF", cls: "num", f: (x) => num(x, 1) + "%" },
        { k: "pct_bandera_roja", t: "% con bandera roja", cls: "num", f: (x) => num(x, 1) + "%" },
        { k: "indice_promedio", t: "Índice", cls: "num", f: (x) => score(x) },
      ], g.aristas)}</details>`);
    }
  } catch (e) { if (pedido === red.pedido) error(el, e, () => cargarRed(params, titulo, false)); }
}

async function cargarEjemplosRed() {
  const el = $("#red-ejemplos");
  try {
    const ejemplos = await api("/api/onc/red/ejemplos");
    el.innerHTML = `<span class="nota">Ejemplos:</span>` + ejemplos.map((e, i) =>
      `<button type="button" class="ejemplo" data-i="${i}" title="${esc(e.descripcion)}">${esc(e.titulo)}</button>`).join("");
    el.querySelectorAll("button.ejemplo").forEach((b) => b.addEventListener("click", () => {
      const e = ejemplos[b.dataset.i];
      red.historial = [];
      cargarRed(e.parametros, e.titulo);
      $("#red-descripcion")?.remove();
      el.insertAdjacentHTML("beforeend", `<p class="nota" id="red-descripcion">${esc(e.descripcion)}</p>`);
    }));
    return ejemplos;
  } catch (e) { el.innerHTML = ""; return []; }
}

async function cargarGrafos() {
  grafoFlujo($("#grafo-flujo"));
  const ejemplos = await cargarEjemplosRed();
  red.historial = [];
  const primero = ejemplos[0] || { parametros: { limit: 20 }, titulo: "Las 20 relaciones de mayor monto" };
  cargarRed(primero.parametros, primero.titulo);
  const el = $("#grafo-correlaciones");
  cargando(el, MSG_PRIMER_CALCULO);
  try {
    grafoCorrelaciones(el, await api("/api/onc/validacion"));
  } catch (e) { error(el, e, cargarGrafos); }
}

// ─── manual: español / ingles ─────────────────────────────────────────────
function idiomaManual(idioma) {
  const en = idioma === "en";
  document.querySelectorAll("#panel-manual [data-lang-es]").forEach((n) => { n.hidden = en; });
  document.querySelectorAll("#panel-manual [data-lang-en]").forEach((n) => { n.hidden = !en; });
  document.querySelectorAll("#panel-manual [data-idioma]").forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.idioma === idioma)));
  try { localStorage.setItem("integridad.idioma_manual", idioma); } catch (_) { /* modo privado */ }
}

// ─── navegacion ───────────────────────────────────────────────────────────
const CARGAS = { resumen: cargarResumen, procesos: cargarProcesos, organismos: cargarOrganismos,
  proveedores: cargarProveedores, benford: cargarBenford, grafos: cargarGrafos, metodologia: cargarMetodologia,
  calidad: cargarCalidad, fuentes: cargarFuentes, manual: null, acerca: null };
const cargados = new Set();

function mostrar(panel) {
  if (!(panel in CARGAS)) panel = "resumen";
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
      saf || cuit ? `Red ${saf ? "del SAF " + saf : ""}${saf && cuit ? " y " : ""}${cuit ? "del CUIT " + cuit : ""}`
        : `Las ${f.limit.value} relaciones de mayor monto`);
  });
  $("#menu-btn").addEventListener("click", () => $("#sidebar").classList.toggle("abierto"));
  document.querySelectorAll("#panel-manual [data-idioma]").forEach((b) =>
    b.addEventListener("click", () => idiomaManual(b.dataset.idioma)));
  let idioma = null;
  try { idioma = localStorage.getItem("integridad.idioma_manual"); } catch (_) { /* modo privado */ }
  idiomaManual(idioma || ((navigator.language || "es").startsWith("es") ? "es" : "en"));
  window.addEventListener("hashchange", () => mostrar(location.hash.slice(1)));
  mostrar(location.hash.slice(1) || "resumen");
});
