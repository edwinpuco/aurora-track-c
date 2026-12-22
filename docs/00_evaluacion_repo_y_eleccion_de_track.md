# Evaluación del repositorio del curso y elección de track

Fecha de revisión: 2026-12-20 · Repositorio: `hetline/ai-in-production-mai-class` (commit `a553631`, fusión del PR #1 de `carlos-ochoa/ai-in-production-mai-class`).

## 1. Qué contiene el repositorio

| Carpeta / archivo | Qué es | Relevancia para las tareas |
|---|---|---|
| `harnesses/README.md` | Guía de uso de los harnesses, reglas, versiones oficiales y problemas comunes | **Obligatoria**: define qué se puede cambiar y qué no |
| `harnesses/track_a/` | `harness_a.py` (a-1.1) + `A1_servir_y_medir.ipynb`: vLLM 0.34.0 con Qwen2.5-1.5B-Instruct en una T4, carga de lazo cerrado de 1 a 64 clientes | Tarea 2 y proyecto del track A |
| `harnesses/track_b/` | `harness_b.py` (b-1.1) + `B1_preparar_y_medir.ipynb`: generador de solicitudes de crédito, GBM de línea base, candidato, PSI, reproducibilidad, en Databricks | Tarea 2 y proyecto del track B |
| `harnesses/track_c/` | `harness_c.py` (c-1.0) + `C1_medir.ipynb`: DistilBERT ajustado en Banking77, medido en CPU (accuracy, p50/p95/p99 batch 1, tamaño, RSS) | Tarea 2 y proyecto del track C |
| `activities/unit_2`, `2.1_scaling_data.ipynb` | Pandas vs Spark, generador de datasets | Apoyo de S3 (escalar datos) |
| `activities/unit_4` | MLflow, jobs programados, actividad de despliegue en Databricks | Apoyo del track B (S6) |
| `activities/unit_6/quantization.ipynb` | Ejemplo de cuantización FP32/FP16 vs INT8 y su trade-off | Apoyo del track C (S4) |

## 2. Verificaciones que hicimos

| Verificación | Resultado |
|---|---|
| SHA-256 (12 primeros) de cada harness contra la tabla oficial | `harness_a.py` **fb183dae205e** ✔ · `harness_b.py` **b93bd7ceb35b** ✔ · `harness_c.py` **25b868f8154c** ✔ |
| URL de descarga que usan los notebooks (repo `carlos-ochoa`) | Responde 200 y su hash coincide con el oficial ✔ |
| Modelo de línea base del track C (`hetline/aurora-distilbert-banking77`) | Público. DistilBERT de 6 capas, 77 etiquetas **en orden alfabético** (igual que `cargar_banking77`), `transformers` 5.24 ✔ |
| Vocabulario de los estudiantes que usaremos (`google/bert_uncased_L-*`) | Mismo `vocab.txt` que `distilbert-base-uncased` (hash `07eced375cec144d`) ✔: un solo tokenizer para el profesor y el estudiante |
| `vllm==0.34.0` (track A) | Publicado en PyPI ✔ |
| Librería `tokenizers` | **La versión 1.0 cambió su API**: ya no existe `enable_truncation`/`encode` en `Tokenizer`; ahora hay que asignar `Truncation`/`Padding` y llamar a `compile()`. Nuestro código soporta 0.22 y 1.0 (probado con ambas, ids idénticos) |

## 3. Observaciones sobre los harnesses (qué cuidar al medir)

**Fortalezas.** Siguen las reglas de "benchmarking honesto" de S4: semilla fija (77), calentamiento, 3 corridas con mediana, percentiles y no promedios, la calidad se mide en el mismo conjunto, y el hash del harness queda en cada fila, así que nadie puede mejorar su número cambiando cómo se mide.

**Puntos finos, por track:**

* **A:** el goodput solo considera el SLO de **TTFT**; el requisito de ITL p95 ≤ 50 ms hay que revisarlo aparte en la tabla. `H.costo()` divide el precio por hora de la GPU entre las solicitudes por hora **a ese nivel de carga**, es decir, supone una utilización del 100%. El costo real a la utilización de operación (60-70%, S1) es mayor.
* **B:** el candidato (`entrenar_candidato`) quita la región y agrega el buró, que falta en ~70% de las solicitudes del oriente: mejora el promedio y es fácil que empeore un segmento (el gate tiene que ser por región). El generador trae un cambio de unidades en `ingreso_mensual` (canal app) a partir de un día entre el 8 y el 12: es el incidente que el monitoreo debe detectar. La huella por fila se calcula con `iterrows`, que puede dominar el tiempo de escritura.
* **C:**
  1. La latencia la mide la función `predecir` completa: **incluye el tokenizer**. Es correcto (así lo vive el usuario), pero hay que separarlo para el análisis.
  2. El RSS es del **proceso entero** (Python + torch + datos). Entre variantes solo es comparable si se reinicia el entorno; lo resolvimos midiendo **cada variante en un proceso nuevo** y guardando además la memoria incremental del modelo.
  3. El tamaño es el de la ruta que uno pase. Para ser honestos, nuestros paquetes incluyen el `tokenizer.json`, porque también se descarga.
  4. Colab no es un teléfono: hace falta un factor de traducción explícito (supuesto) y validarlo midiendo en un dispositivo real (navegador).

## 4. Comparación de los tracks

| Criterio | A · Asistente LLM | B · Scoring de crédito | C · Clasificador en la app |
|---|---|---|---|
| Entorno | Colab **GPU T4** (cuota de GPU, sesiones que se cortan) | **Databricks Free** (serverless, cuotas, Unity Catalog, Jobs) | Colab **CPU** (sin cuota práctica) |
| Cómputo para tarea 2 + proyecto | 1 barrido = 15-25 min de T4 sin tocar nada; el proyecto pide la base, ≥ 2 palancas por separado y juntas, la base con prefijo compartido y el pico de 60 → **6-9 barridos ≈ 2-4 h de T4** | 7 + 7 días de job, monitoreo y gate; varias horas repartidas en la cuota diaria | Medir todas las variantes ≈ 20 min de CPU; destilar ≈ 15 min de GPU (o ~90 min de CPU) |
| Riesgo técnico principal | Que vLLM no arranque en la T4 o que la cuota de GPU se agote a mitad de un barrido | Fricción de la plataforma (permisos de UC, serverless, jobs) | Paridad Python ↔ teléfono (tokenizer) y que el estudiante pequeño no llegue a la calidad |
| Cambio de requisitos | TTFT p95 ≤ 500 ms con 60 conversaciones de 1,000 tokens en una T4: probablemente **imposible**, y se resuelve con "no se puede, y este es el número" | 3x volumen y guardar las 3 variables que más pesaron (explicabilidad por decisión) | 2 GB de RAM y ≤ 15 MB: **obliga** a una decisión de arquitectura (destilar), medible |
| Qué tan "diagnosticable" | Alta (prefill vs decode, codo) | Alta (etapas del job, segmentos, PSI) | Alta (tokenizer vs modelo, embeddings vs capas, Pareto) |
| Entregable que queda funcionando | Servidor en Colab (efímero) | Pipeline y job en Databricks | **Modelo corriendo en el navegador de un teléfono**, sin servidor |
| Reproducibilidad por terceros | Media (depende de la GPU) | Media (depende del workspace) | **Alta** (CPU de Colab + página estática) |

## 5. Decisión: **track C**

1. **Menor riesgo de no poder medir.** La rúbrica premia medir con honestidad (tarea 2: 40% medición; proyecto: 25% medición y 35% diagnóstico). En C nada depende de una GPU con cuota ni de una plataforma con permisos: si una corrida sale ruidosa, se repite en minutos.
2. **El cambio de requisitos produce una decisión clara y medible.** Ninguna cuantización de DistilBERT cabe en 15 MB, ni en 30 MB (INT8 ≈ 67 MB, INT4 ≈ 35 MB). Eso obliga a destilar a un estudiante pequeño y a apoyarse en la cascada a la nube, con números que justifican cada paso.
3. **Cubre el temario completo.** S1 (presupuestos y sizing), S2 (patrones: embebido, cascada, fallback, offline primero), S4 (cuantización, destilación, ONNX, poda), S5 (runtime de borde, paridad, flota, kill switch) y S6 (rollout gradual, telemetría, gates).
4. **Deja algo que se puede mostrar:** la página corre el modelo en el teléfono, sin red, y mide su propia latencia con el mismo método que el harness.

**Cuándo convendría otro track.** El B, si su trabajo diario es de datos o plataformas en Databricks: el incidente, el gate y el postmortem son muy cercanos a operar sistemas reales. El A, si tienen acceso estable a una GPU y les interesa el serving de LLMs; el riesgo está en la cuota.

## 6. Qué se preparó (mapa de la carpeta `aurora-track-c/`)

| Entrega | Archivo |
|---|---|
| Tarea 1 · hoja de presupuestos | `docs/tarea1/01_hoja_presupuestos.md` (+ `hoja_presupuestos.csv`) |
| Tarea 1 · design doc | `docs/tarea1/02_design_doc.md` |
| Tarea 1 · ADRs | `docs/tarea1/adr/ADR-001-*.md`, `ADR-002-*.md` |
| Tarea 2 · notebook | `notebooks/C1_tarea2_linea_base.ipynb` |
| Tarea 2 · página de análisis | `docs/tarea2/analisis_tarea2.md` |
| Proyecto · notebook | `notebooks/C2_proyecto_track_c.ipynb` |
| Proyecto · código | `src/aurora_c.py`, `src/medir_variante.py`, `web/` |
| Proyecto · design doc final, ADR-003, plan de flota | `docs/proyecto/` |
