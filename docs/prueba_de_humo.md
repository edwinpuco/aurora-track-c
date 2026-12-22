# Prueba de humo (validación del código antes de correrlo en Colab)

**Qué es y qué no es.** Se ejecutaron las **celdas reales** de los dos notebooks en una PC con Windows y CPU, con `google.colab` simulado, sin los `!pip` y con la destilación limitada a 2 épocas. Sirve para comprobar que el código corre de punta a punta. **Sus números no son de la entrega**: el hardware no es Colab y los estudiantes están entrenados de menos. Todos los números de los documentos salen de Colab CPU y del teléfono.

Entorno: Python 3.12.8 · torch 2.16.0+cpu · transformers 5.27.1 · tokenizers 0.23.3 · onnxruntime 1.32.0 · onnx 1.24.0 · scikit-learn 1.10.0 · Node 22.12 + onnxruntime-node 1.31.1 · 2026-12-20/21.

## Resultado

| Prueba | Resultado |
|---|---|
| `C1_tarea2_linea_base.ipynb` (13 celdas de código) | ✔ todas, en 182 s |
| `C2_proyecto_track_c.ipynb` (23 celdas de código) | ✔ todas, en 817 s (con los estudiantes ya destilados en la corrida anterior) |
| `harness_sha` en todas las filas del CSV | `25b868f8154c` ✔ |
| Tokenizer ligero contra `AutoTokenizer` | 100% de ids iguales ✔ |
| ONNX FP32 contra PyTorch (DistilBERT y estudiante) | 100% de predicciones iguales ✔ |
| Tamaños de los paquetes (modelo + tokenizer) | DistilBERT INT8 68.1 MB · 4×512 INT8 29.7 MB · 4×256 INT8 **12.1 MB** · 2×128 INT8 5.2 MB: coinciden con las cuentas de la tarea 1 |
| Tokenizer de JavaScript contra Python | 13,095/13,095 textos ✔ (Banking77 completo + casos difíciles) |
| Paquete web en JavaScript (onnxruntime-node) | sha256 ✔ · ids 300/300 ✔ · predicción 295/300 (diferencias de redondeo INT8 entre versiones del runtime) |

## Errores que encontró y que se corrigieron

1. **Los checkpoints de `google/bert_uncased_L-4_H-256/512` están en el formato antiguo de PyTorch**: torch ≥ 2.6 no los carga con `weights_only=True`. **Habría fallado en Colab.** Se agregó `aurora_c.cargar_estudiante`, que usa el checkpoint oficial de Google con `weights_only=False` y verifica que solo falte la cabeza de clasificación nueva.
2. **`open(..., "w")` sin `encoding`**: fallaba en Windows con "≈". Ahora todo usa UTF-8.
3. **`tokenizers` 1.0 cambió su API**: el código soporta 0.2x y 1.0 (probado con ambas).

## Qué observar cuando corran en Colab

* Con 2 épocas, el estudiante 4×256 llegó a 69% y la regla de la cascada mandó 64% a la nube. Con las épocas completas (20) se espera ~89-90%. Si en Colab el sistema en cascada **no** cumple ≥ 90% con ≤ 15% a la nube, no se ajusta el umbral a mano: se aplica la regla de ADR-003 y se documenta en "Lo que no funcionó".
* La memoria incremental de la cascada incluye los dos modelos (el del teléfono y el de la nube), porque corren en el mismo proceso: para el presupuesto de memoria del teléfono vale la fila `mini_int8`.
