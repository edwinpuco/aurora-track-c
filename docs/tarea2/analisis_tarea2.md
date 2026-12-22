# Tarea 2 · Medir el "antes": la línea base contra los presupuestos (track C)

## 1. Contra la tarea 1

DistilBERT de línea base (PyTorch FP32) medido con el notebook C1 y el harness oficial, sin modificarlos.

| Presupuesto (tarea 1) | Objetivo | Medido | ¿Cumple? | Por cuánto |
|---|---|---|---|---|
| Tokenizer + modelo, p95 en Colab [#1b] | ≤ 13 ms | **136.9 ms** (p50 54.6) | No | **10.5x** el objetivo |
| …estimado en el teléfono, k = 3 [#1a] | ≤ 39 ms | ~411 ms | No | 10.5x (supuesto S3) |
| Tamaño de descarga [#11] | ≤ 30 MB | **268.8 MB** | No | **9.0x** el límite |
| Memoria incremental [#7] | ≤ 150 MB | **~485 MB** (RSS 835 − 350) | No | 3.2x |
| Accuracy en test, 3,080 consultas [#8] | ≥ 90% | **91.23%** | **Sí** | +1.2 puntos |
| Tráfico a la nube [#9] | ≤ 15% | 0% (todavía no hay cascada) | — | — |

La línea base **ya cumple la calidad** y no cumple ninguno de los demás: le sobran ~10x de latencia, ~9x de tamaño y ~3x de memoria. El modelo es lo bastante bueno, pero no cabe en el teléfono ni llega a tiempo.

## 2. Por qué los números salen así

* **El tokenizer no es el problema, el modelo sí.** El tokenizer toma 0.47 / 0.74 ms (p50 / p95) y el modelo 54.4 / 169.2 ms: el tokenizer es **0.8%** del tiempo. Cuando el modelo se achique 10x o más, el tokenizer empezará a pesar.
* **Las consultas son cortas:** 15.1 tokens de media (p95 31), y solo 0.19% llega al tope de 64. Con batch 1, cada MatMul es pequeña y pesa el overhead por operador de PyTorch, que es lo que ONNX Runtime fusiona.
* **El tamaño es de arquitectura, no de precisión.** De 67.0 M parámetros, 23.8 M (36%) son embeddings y 42.5 M están en las 6 capas: 268 MB a 4 bytes por parámetro. En INT8 serían ~67 MB y en INT4 ~34 MB: **ninguna cuantización llega a 30 MB**.
* **La memoria** es ~2x el archivo: los pesos FP32 más PyTorch, transformers y los buffers.
* **La referencia TF-IDF + LogReg** da 89.38%, con p95 de 10.5 ms y 15.1 MB. Queda bajo el 90%, así que sola no sirve.

## 3. Dónde está el cuello y qué palanca movemos primero

Las brechas grandes son dos, latencia (10.5x) y tamaño (9x), pero **el tamaño decide la palanca**: cambiar de runtime o cuantizar baja la latencia 2-4x, pero nunca deja a DistilBERT bajo 30 MB. La primera palanca es **destilar a un estudiante de 4 capas × 256, en INT8 y con ONNX Runtime** (ADR-002): mueve a la vez el tamaño (~12 MB), la latencia (~8x según la predicción) y la memoria. La calidad que pierda la recupera la cascada a la nube (ADR-001). La predicción de cada técnica, con su porqué, quedó escrita antes de medir en `predicciones_track_c.json`.

## 4. Condiciones

| | |
|---|---|
| Hardware | Google Colab, entorno CPU: Intel Xeon @ 2.20 GHz, 2 vCPU. El harness fija 2 hilos y la semilla 77 |
| Versiones | Harness c-1.0, sha `25b868f8154c` (verificado con `assert`) · Python 3.13.18 · torch 2.14.1+cpu · transformers 5.24.1 · onnxruntime 1.32.0 · scikit-learn 1.6.1 |
| Variación entre las 3 corridas | p95 de **136.9 / 173.2 / 135.5 ms**, dispersión de 27.5%. Como pasaba de 15%, **se repitió** la medición; la primera había dado 178.6 / 221.7 / 173.6 ms (26.9%). La dispersión viene de la CPU compartida de Colab, no del modelo: se reporta la repetición, y las dos filas quedan en el CSV. La accuracy fue idéntica en ambas (91.23%) |
| Memoria | La repetición corrió en el mismo proceso, así que su RSS (1,197 MB) cuenta el modelo dos veces. Se usa la primera medición, con el proceso limpio (835 MB) |

**Se entrega:** el notebook `C1_tarea2_linea_base.ipynb` ejecutado, la tabla `resultados_track_c.csv`, la gráfica `pareto_track_c.png`, las predicciones `predicciones_track_c.json` y, como apoyo, `desglose_latencia_tarea2.json` y `contra_tarea1.csv`.
