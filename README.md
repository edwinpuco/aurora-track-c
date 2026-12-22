# Aurora · Track C · El clasificador de intenciones, del notebook al teléfono

Proyecto de **Optimizar y escalar sistemas de IA (edge y cloud)**, Universidad Casa Grande. El sistema es el buscador de ayuda de la app de Aurora: clasifica lo que escribe el cliente en una de 77 intenciones (Banking77) y lo lleva al flujo correcto. Un modelo destilado e INT8 corre **en el teléfono** y, cuando duda, la consulta se deriva a DistilBERT **en la nube**.

## Estructura

```
aurora-track-c/
├── docs/
│   ├── 00_evaluacion_repo_y_eleccion_de_track.md   evaluación del repo del curso y por qué el track C
│   ├── tarea1/   01_hoja_presupuestos.md (+ .csv) · 02_design_doc.md · adr/ADR-001, ADR-002
│   ├── tarea2/   analisis_tarea2.md (página de análisis de la línea base)
│   └── proyecto/ design_doc_final.md · adr/ADR-003 · plan_flota.md
├── notebooks/
│   ├── C1_tarea2_linea_base.ipynb    tarea 2: C1 oficial + diagnóstico + predicciones (Colab CPU)
│   ├── C2_proyecto_track_c.ipynb     proyecto: destilar, exportar, medir, cascada, cambio de requisitos, web
│   └── fuentes/*.nbsrc               fuentes legibles de los notebooks
├── src/
│   ├── aurora_c.py         predictores ONNX, cascada, destilación, exportación, paridad, umbrales
│   └── medir_variante.py   mide UNA variante con harness_c.py en un proceso nuevo (memoria comparable)
├── web/                    la app en el navegador (ONNX Runtime Web), con flota y benchmark
│   ├── index.html · app.js · tokenizer.js · sw.js
│   ├── servir.ps1          servidor local sin instalar nada
│   └── descargar_vendor.ps1  baja ONNX Runtime Web para funcionar sin CDN ni red
└── tools/build_notebooks.ps1  regenera los .ipynb desde notebooks/fuentes (inserta src/*.py)
```

## Reglas del curso que este repositorio respeta

* `harness_c.py` **no se modifica ni se copia aquí**: los notebooks lo bajan del repositorio oficial y verifican `c-1.0 · 25b868f8154c` con un `assert` antes de medir.
* Lo único que cambia entre variantes es la función `predecir`. Todas se miden con `H.medir(...)`, en Colab **CPU**, con 2 hilos, la misma sesión y las mismas condiciones que la línea base.
* El test (3,080) no se usa para elegir nada: el mejor epoch de cada estudiante y el umbral de la cascada se eligen en una validación del 10% separada del train.
* No se borran filas del CSV; una medición ruidosa se repite (`REMEDIR = True`) y se anota.

## Cómo correrlo

### Tarea 2 (≈ 15 min)
1. Abrir `notebooks/C1_tarea2_linea_base.ipynb` en Colab (*Archivo → Subir notebook*).
2. *Entorno de ejecución → Cambiar tipo → CPU*. *Ejecutar todo*. No tocar el notebook mientras mide.
3. Se descargan `resultados_track_c.csv`, `predicciones_track_c.json`, `pareto_track_c.png`, `desglose_latencia_tarea2.json` y `contra_tarea1.csv`. Con ellos se completan los ⟦…⟧ de `docs/tarea2/analisis_tarea2.md`.

### Proyecto (≈ 15 min de GPU + 30 min de CPU)
1. Abrir `notebooks/C2_proyecto_track_c.ipynb` en Colab con **GPU T4**. Correr las **partes 0 y 1**: destilación de 3 estudiantes, variantes de control, ONNX, INT8 y paridad. Todo queda en `MyDrive/aurora_track_c/`.
2. Subir `predicciones_track_c.json` (de la tarea 2) a esa carpeta de Drive, para comparar lo predicho con lo medido.
3. *Cambiar tipo → CPU*. Correr la **parte 0** otra vez, **saltar la parte 1** (los modelos ya están en Drive) y correr las **partes 2 a 6** con `REMEDIR = True` en la primera celda de la parte 2. Si una variante sale con dispersión > 15%, repetirla con `medir("<variante>")` en una celda nueva. Se descargan `entrega_proyecto_track_c.zip` (CSV, gráficas, tablas y `resumen_resultados.md`) y `web_export.zip`.
4. Sin GPU también funciona: la parte 1 en CPU tarda ~1.5 h.

### La app en el navegador (el "edge")
1. Descomprimir `web_export.zip` dentro de `web/`: quedan `manifest.json`, `bench.json` y `modelos/1.0.0/`.
2. (Opcional, para que funcione sin red) `powershell -ExecutionPolicy Bypass -File web\descargar_vendor.ps1`.
3. En la PC: `powershell -ExecutionPolicy Bypass -File web\servir.ps1` y abrir <http://localhost:8080>.
4. **En un teléfono** (necesita https): publicar `web/` en GitHub Pages, abrir la URL en el teléfono, pulsar **Medir** y descargar el JSON de resultados. Con eso se mide el factor k (teléfono/Colab) y se completan las filas "teléfono" del design doc. Para probar el modo sin conexión: cargar la página una vez, activar el modo avión y recargar.

### Regenerar los notebooks después de editar `src/` o `notebooks/fuentes/`
`powershell -ExecutionPolicy Bypass -File tools\build_notebooks.ps1`

## Resultados (Colab CPU, harness c-1.0 · sha `25b868f8154c`)

| | Línea base (DistilBERT, PyTorch FP32) | **Final: estudiante 4×256 destilado + INT8 + ONNX** |
|---|---|---|
| Accuracy (3,080 de prueba) | 91.23% | **91.30%** |
| p95 batch 1 en Colab | 170.8 ms | **3.56 ms** (48x) |
| Tamaño (modelo + tokenizer) | 268.8 MB | **12.1 MB** (≤ 15 MB) |
| Memoria incremental | 511 MB | **104 MB** |
| En el navegador (Edge en PC, ONNX Runtime Web) | — | p95 3.55 ms · accuracy 91.27% · paridad de ids 100% |
| **En un teléfono real** (Moto G72, Chrome, WASM 1 hilo) | — | **p95 28.2 ms** (≤ 39 ms) · accuracy 91.27% · k = 7.9 |
| Tráfico a la nube (umbral elegido en validación) | — | 0% |

Todas las tablas están en `resultados/proyecto/tablas/resumen_resultados.md`; el análisis, en `docs/proyecto/design_doc_final.md`.

**La app publicada:** https://edwinpuco.github.io/aurora-track-c/ (rama `gh-pages`, generada con `git subtree split --prefix web`). Pulsar **Medir** desde cualquier teléfono.

**Límites:** el teléfono medido es de gama media (6 GB), no el de gama baja del enunciado. Los p95 de las variantes grandes de DistilBERT varían 30-99% entre corridas en Colab (CPU compartida).
