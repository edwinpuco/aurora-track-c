/*
 * app.js · Aurora Track C: el clasificador en el navegador (el "edge" más fácil de probar, S5).
 *
 *  1. Lee manifest.json (flota): kill switch, versión estable, candidata y % de rollout.
 *  2. Baja model.onnx y tokenizer.json de la versión que le toca y verifica su sha256.
 *  3. Clasifica con ONNX Runtime Web (WASM) y aplica la cascada por confianza.
 *  4. Mide como el harness: paridad del tokenizer, latencia batch 1 (500 consultas,
 *     20 de calentamiento, 3 corridas, mediana) y accuracy en las 3,080 de prueba.
 *  5. Lleva telemetría agregada por versión, sin guardar textos.
 */
"use strict";

const ORT_VERSION = "1.31.1";
const CDN_ORT = `https://cdn.jsdelivr.net/npm/onnxruntime-web@${ORT_VERSION}/dist/`;
const URL_NUBE = null; // endpoint del modelo grande; null = demo (no se llama a ningún servidor)

const E = { manifest: null, sel: null, info: null, sesion: null, tok: null, umbral: 0.5, clases: [],
            bytes: 0, cargaMs: 0, ort: "", hilos: 1, ultimoBench: null };
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// ------------------------------------------------------------------ utilidades
function cargarScript(src) {
  return new Promise((ok, mal) => {
    const s = document.createElement("script");
    s.src = src; s.onload = ok; s.onerror = () => mal(new Error("no se pudo cargar " + src));
    document.head.appendChild(s);
  });
}

async function sha256Hex(buf) {
  if (!(self.crypto && crypto.subtle)) return null; // fuera de https/localhost no hay WebCrypto
  const h = await crypto.subtle.digest("SHA-256", buf);
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function percentil(v, p) { // mismo cálculo que harness_c._percentil
  const s = [...v].sort((a, b) => a - b);
  const k = (s.length - 1) * p / 100, f = Math.floor(k), c = Math.min(f + 1, s.length - 1);
  return s[f] + (s[c] - s[f]) * (k - f);
}
const mediana = (v) => percentil(v, 50);
const pausa = () => new Promise((r) => setTimeout(r, 0));

function idDispositivo() {
  let id = localStorage.getItem("aurora_id_dispositivo");
  if (!id) {
    id = self.crypto && crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2);
    localStorage.setItem("aurora_id_dispositivo", id);
  }
  return id;
}

async function cubeta(id) { // 0..99, estable por dispositivo: decide si recibe la versión candidata
  const h = await sha256Hex(new TextEncoder().encode(id));
  if (h) return parseInt(h.slice(0, 8), 16) % 100;
  let x = 0; for (const c of id) x = (x * 31 + c.charCodeAt(0)) >>> 0; return x % 100;
}

// ------------------------------------------------------------------ carga
async function cargarOrt() {
  try {
    await cargarScript("vendor/ort.wasm.min.js");
    ort.env.wasm.wasmPaths = new URL("vendor/", location.href).href;
    E.ort = `onnxruntime-web ${ORT_VERSION} (local, vendor/)`;
  } catch (_) {
    await cargarScript(CDN_ORT + "ort.wasm.min.js");
    ort.env.wasm.wasmPaths = CDN_ORT;
    E.ort = `onnxruntime-web ${ORT_VERSION} (CDN)`;
  }
  E.hilos = self.crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency || 1) : 1;
  ort.env.wasm.numThreads = E.hilos;
}

async function descargarVerificado(url, shaEsperado) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  const buf = await r.arrayBuffer();
  const sha = await sha256Hex(buf);
  if (sha !== null && sha !== shaEsperado) throw new Error(`sha256 no coincide en ${url}: el archivo no es el publicado`);
  return { buf, verificado: sha !== null };
}

async function elegirVersion(m) {
  const b = await cubeta(idDispositivo());
  if (m.kill_switch) return { version: null, cubeta: b, motivo: "kill switch activo: modo " + (m.modo_si_falla || "solo_nube") };
  if (m.candidata && m.versiones[m.candidata] && b < (m.porcentaje_candidata || 0))
    return { version: m.candidata, cubeta: b, motivo: `candidata (cubeta ${b} < ${m.porcentaje_candidata}%)` };
  return { version: m.estable, cubeta: b, motivo: `estable (cubeta ${b})` };
}

async function iniciar() {
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
  try {
    await cargarOrt();
    const r = await fetch("manifest.json", { cache: "no-store" });
    if (!r.ok) throw new Error("No hay manifest.json: descompriman web_export.zip (del notebook C2) dentro de web/.");
    E.manifest = await r.json();
    $("flota").textContent = JSON.stringify({ ...E.manifest, versiones: Object.keys(E.manifest.versiones) }, null, 1);
    E.sel = await elegirVersion(E.manifest);
    if (!E.sel.version) { pintarEstado(); return; }
    E.info = E.manifest.versiones[E.sel.version];
    const t0 = performance.now();
    const [m, t] = await Promise.all([descargarVerificado(E.info.modelo, E.info.sha256_modelo),
                                      descargarVerificado(E.info.tokenizer, E.info.sha256_tokenizer)]);
    E.tok = new BertTokenizer(JSON.parse(new TextDecoder().decode(t.buf)), E.info.max_length);
    E.sesion = await ort.InferenceSession.create(new Uint8Array(m.buf),
      { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
    E.cargaMs = performance.now() - t0;
    E.bytes = m.buf.byteLength + t.buf.byteLength;
    E.verificado = m.verificado && t.verificado;
    E.umbral = E.info.umbral; E.clases = E.info.clases;
    $("btnClasificar").disabled = false; $("btnBench").disabled = false;
  } catch (err) {
    E.error = err.message;
    sumarTelemetria(E.sel && E.sel.version || "sin_version", { error: true });
  }
  pintarEstado();
  pintarTelemetria();
}

function pintarEstado() {
  const filas = [];
  const chip = (txt, cls) => `<span class="chip ${cls}">${esc(txt)}</span>`;
  if (E.error) filas.push(["Error", chip(E.error, "mal") + " → la app sigue en modo solo nube"]);
  if (E.sel && !E.sel.version) filas.push(["Modelo local", chip(E.sel.motivo, "aviso")]);
  if (E.info) {
    filas.push(["Versión", `${esc(E.sel.version)} · ${esc(E.sel.motivo)}`]);
    filas.push(["Origen", esc(E.info.origen || "")]);
    filas.push(["Descarga", `${(E.bytes / 1e6).toFixed(2)} MB (modelo + tokenizer) · sha256 ` +
      (E.verificado ? chip("verificado", "ok") : chip("sin verificar (no es https)", "aviso"))]);
    filas.push(["Umbral de la cascada", `${E.umbral} · debajo de esto la consulta va a la nube`]);
    filas.push(["Carga", `${E.cargaMs.toFixed(0)} ms (descarga + sesión)`]);
  }
  filas.push(["Runtime", `${esc(E.ort)} · WASM · ${E.hilos} hilo(s)` + (self.crossOriginIsolated ? "" : " (sin aislamiento: 1 hilo)")]);
  filas.push(["Dispositivo", `${esc(navigator.userAgent)} · núcleos ${navigator.hardwareConcurrency || "?"} · RAM ${navigator.deviceMemory ? navigator.deviceMemory + " GB (aprox.)" : "?"}`]);
  filas.push(["Red", navigator.onLine ? chip("en línea", "ok") : chip("sin conexión", "aviso")]);
  $("estado").innerHTML = filas.map(([a, b]) => `<tr><th>${a}</th><td>${b}</td></tr>`).join("");
}

// ------------------------------------------------------------------ inferencia
async function inferir(texto) {
  const t0 = performance.now();
  const ids = E.tok.codificar(texto);
  const t1 = performance.now();
  const n = ids.length;
  const feeds = {
    input_ids: new ort.Tensor("int64", BigInt64Array.from(ids, (x) => BigInt(x)), [1, n]),
    attention_mask: new ort.Tensor("int64", new BigInt64Array(n).fill(1n), [1, n]),
  };
  if (E.sesion.inputNames.includes("token_type_ids")) feeds.token_type_ids = new ort.Tensor("int64", new BigInt64Array(n), [1, n]);
  const salida = await E.sesion.run(feeds);
  const z = salida[E.sesion.outputNames[0]].data;
  const t2 = performance.now();
  let max = -Infinity; for (const v of z) if (v > max) max = v;
  const ex = Array.from(z, (v) => Math.exp(v - max)); const s = ex.reduce((a, b) => a + b, 0);
  const p = ex.map((v) => v / s);
  const orden = p.map((v, i) => [v, i]).sort((a, b) => b[0] - a[0]);
  return { ids, pred: orden[0][1], conf: orden[0][0], top: orden.slice(0, 3), msTok: t1 - t0, msModelo: t2 - t1, ms: t2 - t0 };
}

async function clasificar() {
  const texto = $("consulta").value.trim();
  if (!texto || !E.sesion) return;
  const r = await inferir(texto);
  const local = r.conf >= E.umbral;
  let decision, cls;
  if (local) { decision = "Responde el teléfono"; cls = "ok"; }
  else if (navigator.onLine) { decision = URL_NUBE ? "Confianza baja → consultando la nube" : "Confianza baja → iría a la nube (demo: sin servidor)"; cls = "aviso"; }
  else { decision = "Sin red y confianza baja → respuesta provisional; se confirma al volver la conexión"; cls = "mal"; }
  $("decision").innerHTML = `<span class="chip ${cls}">${decision}</span>`;
  $("top").innerHTML = "<tr><th>Intención</th><th class='num'>Probabilidad</th><th style='width:40%'></th></tr>" +
    r.top.map(([pr, i]) => `<tr><td>${esc(E.clases[i])}</td><td class="num">${(pr * 100).toFixed(1)}%</td>` +
      `<td><div class="barra"><i style="width:${(pr * 100).toFixed(1)}%"></i></div></td></tr>`).join("");
  $("tiempos").textContent = `tokenizer ${r.msTok.toFixed(2)} ms · modelo ${r.msModelo.toFixed(2)} ms · total ${r.ms.toFixed(2)} ms · ${r.ids.length} tokens`;
  sumarTelemetria(E.sel.version, { conf: r.conf, ms: r.ms, nube: !local, sinRed: !navigator.onLine });
  if (!local && navigator.onLine && URL_NUBE) {
    try {
      const resp = await fetch(URL_NUBE, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texto, version_local: E.sel.version }), signal: AbortSignal.timeout(1500) });
      const j = await resp.json();
      $("decision").innerHTML += ` <span class="chip ok">nube: ${esc(j.intencion)}</span>`;
    } catch (_) {
      $("decision").innerHTML += ' <span class="chip mal">la nube no respondió en 1.5 s: se muestra la sugerencia local</span>';
    }
  }
}

// ------------------------------------------------------------------ benchmark (método del harness)
async function benchmark() {
  $("btnBench").disabled = true;
  const prog = $("progreso"); prog.hidden = false;
  try {
    const b = await (await fetch("bench.json")).json();
    const total = b.paridad.length + b.n_calentamiento + b.n_corridas * b.muestra_latencia.length + b.test_textos.length;
    let hecho = 0;
    const avanzar = async (k) => { hecho += k; if (hecho % 50 === 0) { prog.value = hecho / total; await pausa(); } };

    let idsIguales = 0, predIguales = 0;
    for (const c of b.paridad) {
      const r = await inferir(c.texto);
      idsIguales += JSON.stringify(r.ids) === JSON.stringify(c.ids) ? 1 : 0;
      predIguales += r.pred === c.pred ? 1 : 0;
      await avanzar(1);
    }
    for (const t of b.muestra_latencia.slice(0, b.n_calentamiento)) { await inferir(t); await avanzar(1); }
    const corridas = [];
    for (let k = 0; k < b.n_corridas; k++) {
      const ms = [];
      for (const t of b.muestra_latencia) {
        const t0 = performance.now(); await inferir(t); ms.push(performance.now() - t0);
        await avanzar(1);
      }
      corridas.push({ p50: percentil(ms, 50), p95: percentil(ms, 95), p99: percentil(ms, 99) });
    }
    let aciertos = 0, locales = 0, aciertosLocales = 0;
    for (let i = 0; i < b.test_textos.length; i++) {
      const r = await inferir(b.test_textos[i]);
      const ok = r.pred === b.test_etiquetas[i];
      aciertos += ok; if (r.conf >= E.umbral) { locales++; aciertosLocales += ok; }
      await avanzar(1);
    }
    const n = b.test_textos.length;
    const res = {
      fecha: new Date().toISOString(), version_modelo: E.sel.version, umbral: E.umbral,
      paridad_ids: idsIguales / b.paridad.length, paridad_prediccion: predIguales / b.paridad.length,
      p50_ms: mediana(corridas.map((c) => c.p50)), p95_ms: mediana(corridas.map((c) => c.p95)),
      p99_ms: mediana(corridas.map((c) => c.p99)), p95_ms_corridas: corridas.map((c) => c.p95.toFixed(2)).join(" / "),
      accuracy_local_todo: aciertos / n, pct_local: locales / n, pct_nube: 1 - locales / n,
      accuracy_local_aceptadas: locales ? aciertosLocales / locales : null,
      descarga_mb: E.bytes / 1e6, runtime: E.ort, hilos: E.hilos,
      user_agent: navigator.userAgent, nucleos: navigator.hardwareConcurrency || null, ram_gb_aprox: navigator.deviceMemory || null,
      referencia_colab: b.referencia_colab,
    };
    res.k_medido_p95 = res.p95_ms / b.referencia_colab.p95_ms;
    E.ultimoBench = res;
    const fila = (a, v, nota = "") => `<tr><th>${a}</th><td class="num">${v}</td><td class="muted">${nota}</td></tr>`;
    $("bench").innerHTML =
      fila("Paridad de ids del tokenizer", (res.paridad_ids * 100).toFixed(1) + "%", "debe ser 100%") +
      fila("Paridad de predicción vs Python", (res.paridad_prediccion * 100).toFixed(1) + "%", "mismo modelo INT8; diferencias = runtime") +
      fila("Latencia p50 / p95 / p99 (batch 1)", `${res.p50_ms.toFixed(2)} / ${res.p95_ms.toFixed(2)} / ${res.p99_ms.toFixed(2)} ms`, "p95 por corrida: " + res.p95_ms_corridas) +
      fila("Objetivo tokenizer + modelo", res.p95_ms <= 39 ? '<span class="chip ok">p95 ≤ 39 ms</span>' : '<span class="chip mal">p95 > 39 ms</span>',
        "39 de los 50 ms del recorrido; el resto es decisión, UI y margen") +
      fila("Factor k medido (p95 aquí / p95 Colab)", res.k_medido_p95.toFixed(2) + "x", `Colab: ${b.referencia_colab.p95_ms} ms con ${b.referencia_colab.hilos} hilos · supuesto de la tarea 1: 3x`) +
      fila("Accuracy del modelo local (3,080)", (res.accuracy_local_todo * 100).toFixed(2) + "%", "Colab: " + (b.referencia_colab.accuracy * 100).toFixed(2) + "%") +
      fila("Se resuelve en el teléfono", (res.pct_local * 100).toFixed(1) + "%", `nube ${(res.pct_nube * 100).toFixed(1)}% · tope 15%`) +
      fila("Accuracy en lo que se queda local", res.accuracy_local_aceptadas ? (res.accuracy_local_aceptadas * 100).toFixed(2) + "%" : "-") +
      fila("Descarga", res.descarga_mb.toFixed(2) + " MB", "≤ 15 MB tras el cambio de requisitos");
    $("btnDescargar").disabled = false;
  } catch (err) {
    $("bench").innerHTML = `<tr><td class="mal">Error: ${esc(err.message)} (¿falta bench.json?)</td></tr>`;
  } finally {
    prog.hidden = true; $("btnBench").disabled = false;
  }
}

function descargarResultados() {
  const blob = new Blob([JSON.stringify(E.ultimoBench, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `navegador_track_c_${(navigator.platform || "dispositivo").replace(/\W+/g, "_")}.json`;
  a.click();
}

// ------------------------------------------------------------------ telemetría agregada
const CORTES_MS = [5, 10, 20, 50, 100, 200];
function sumarTelemetria(version, ev) {
  const t = JSON.parse(localStorage.getItem("aurora_telemetria") || "{}");
  const v = t[version] || (t[version] = { consultas: 0, a_nube: 0, sin_red_y_dudosa: 0, errores: 0,
    hist_confianza: Array(10).fill(0), hist_latencia_ms: Object.fromEntries([...CORTES_MS.map((c) => ["<=" + c, 0]), [">200", 0]]) });
  if (ev.error) { v.errores++; } else {
    v.consultas++; if (ev.nube) v.a_nube++; if (ev.nube && ev.sinRed) v.sin_red_y_dudosa++;
    v.hist_confianza[Math.min(9, Math.floor(ev.conf * 10))]++;
    const c = CORTES_MS.find((x) => ev.ms <= x); v.hist_latencia_ms[c ? "<=" + c : ">200"]++;
  }
  localStorage.setItem("aurora_telemetria", JSON.stringify(t));
  pintarTelemetria();
}
function pintarTelemetria() {
  const t = JSON.parse(localStorage.getItem("aurora_telemetria") || "{}");
  for (const v of Object.values(t)) v.pct_nube = v.consultas ? +(v.a_nube / v.consultas).toFixed(3) : 0;
  $("telemetria").textContent = JSON.stringify(t, null, 1);
}

// ------------------------------------------------------------------ eventos
$("btnClasificar").addEventListener("click", clasificar);
$("consulta").addEventListener("keydown", (e) => { if (e.key === "Enter") clasificar(); });
$("btnBench").addEventListener("click", benchmark);
$("btnDescargar").addEventListener("click", descargarResultados);
$("btnBorrarTele").addEventListener("click", () => { localStorage.removeItem("aurora_telemetria"); pintarTelemetria(); });
addEventListener("online", pintarEstado);
addEventListener("offline", pintarEstado);
iniciar();
