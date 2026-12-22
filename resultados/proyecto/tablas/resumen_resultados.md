# Resumen de resultados · Track C

Harness c-1.0 · sha 25b868f8154c · {"harness": "c-1.0", "harness_sha": "25b868f8154c", "cpu": "Intel(R) Xeon(R) CPU @ 2.20GHz", "nucleos_visibles": 2, "python": "3.13.18", "torch": "2.14.1+cpu", "hilos_torch": 1, "transformers": "5.24.1"}

## Variantes medidas (CSV oficial + memoria incremental)

| nombre | accuracy | delta_acc_pts | p50_ms | p95_ms | p95_ms_corridas | aceleracion_p95 | tamano_mb | reduccion_tamano | incremento_total_mb | rss_mb | dispersion_p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Línea base · PyTorch FP32 | 0.9123 | 0.0 | 55.77 | 176.62 | 217.61 / 176.62 / 138.44 | 0.97 | 268.8 | 1.0 | 511.2 | 1122.0 | 0.448 |
| DistilBERT · ONNX FP32 | 0.9123 | 0.0 | 19.73 | 50.57 | 50.57 / 49.47 / 52.59 | 3.38 | 268.9 | 1.0 | 554.1 | 1088.0 | 0.062 |
| DistilBERT · ONNX INT8 dinámico | 0.9107 | -0.16 | 15.06 | 38.64 | 38.64 / 24.35 / 39.62 | 4.42 | 68.1 | 3.9 | 264.3 | 810.0 | 0.395 |
| DistilBERT · poda 50% no estructurada | 0.8747 | -3.76 | 54.89 | 162.0 | 162.00 / 206.28 / 155.79 | 1.05 | 268.8 | 1.0 | 507.2 | 1120.0 | 0.312 |
| DistilBERT · 4 de 6 capas | 0.7753 | -13.7 | 37.58 | 139.43 | 139.43 / 86.46 / 139.87 | 1.22 | 212.1 | 1.3 | 458.3 | 1083.0 | 0.383 |
| Estudiante L4-H512 · destilado + ONNX INT8 | 0.9231 | 1.08 | 3.68 | 8.03 | 8.03 / 8.18 / 7.97 | 21.27 | 29.7 | 9.1 | 161.4 | 703.0 | 0.026 |
| Estudiante L4-H256 · destilado + ONNX FP32 | 0.9123 | 0.0 | 2.07 | 3.88 | 3.88 / 3.86 / 9.18 | 44.02 | 45.6 | 5.9 | 142.3 | 685.0 | 1.371 |
| Estudiante L4-H256 · destilado + ONNX INT8 | 0.913 | 0.07 | 3.48 | 7.43 | 3.06 / 7.43 / 7.48 | 22.99 | 12.1 | 22.2 | 104.3 | 647.0 | 0.595 |
| Estudiante L2-H128 · destilado + ONNX INT8 | 0.9 | -1.23 | 0.72 | 1.14 | 1.18 / 1.14 / 1.11 | 149.82 | 5.2 | 51.7 | 73.5 | 615.0 | 0.061 |
| TF-IDF + LogReg (referencia) | 0.8938 | -1.85 | 4.35 | 5.7 | 5.73 / 5.70 / 5.66 | 29.96 | 15.1 | 17.8 | 177.5 | 715.0 | 0.012 |
| Cascada L4-H256 INT8 -> DistilBERT (u=0.00) | 0.913 | 0.07 | 1.75 | 3.51 | 3.36 / 3.55 / 3.51 | 48.66 | 12.1 | 22.2 | 411.1 | 944.0 | 0.054 |
| Línea base · PyTorch FP32 | 0.9123 | 0.0 | 52.67 | 154.77 | 220.48 / 147.28 / 154.77 | 1.1 | 268.8 | 1.0 | 511.2 | 791.0 | 0.473 |
| DistilBERT · ONNX FP32 | 0.9123 | 0.0 | 24.67 | 69.34 | 72.93 / 68.22 / 69.34 | 2.46 | 268.9 | 1.0 | 554.1 | 794.0 | 0.068 |
| DistilBERT · ONNX INT8 dinámico | 0.9101 | -0.22 | 15.59 | 49.02 | 49.77 / 49.02 / 28.83 | 3.48 | 68.1 | 3.9 | 264.3 | 504.0 | 0.427 |
| DistilBERT · poda 50% no estructurada | 0.8747 | -3.76 | 53.72 | 163.6 | 163.60 / 140.59 / 218.24 | 1.04 | 268.8 | 1.0 | 507.2 | 747.0 | 0.475 |
| DistilBERT · 4 de 6 capas | 0.7753 | -13.7 | 35.06 | 90.19 | 78.49 / 168.11 / 90.19 | 1.89 | 212.1 | 1.3 | 458.3 | 698.0 | 0.994 |
| Estudiante L4-H512 · destilado + ONNX INT8 | 0.9231 | 1.08 | 4.38 | 9.84 | 9.84 / 9.78 / 9.95 | 17.36 | 29.7 | 9.1 | 161.4 | 401.0 | 0.017 |
| Estudiante L4-H256 · destilado + ONNX FP32 | 0.9123 | 0.0 | 2.25 | 4.63 | 5.45 / 4.36 / 4.63 | 36.89 | 45.6 | 5.9 | 142.3 | 382.0 | 0.235 |
| Estudiante L4-H256 · destilado + ONNX INT8 | 0.913 | 0.07 | 1.74 | 3.56 | 3.56 / 3.55 / 3.57 | 47.98 | 12.1 | 22.2 | 104.3 | 344.0 | 0.006 |
| Estudiante L2-H128 · destilado + ONNX INT8 | 0.9 | -1.23 | 0.69 | 1.12 | 1.12 / 1.12 / 1.21 | 152.5 | 5.2 | 51.7 | 73.5 | 313.0 | 0.08 |
| TF-IDF + LogReg (referencia) | 0.8938 | -1.85 | 5.62 | 6.75 | 5.38 / 6.75 / 7.61 | 25.3 | 15.1 | 17.8 | 177.5 | 417.0 | 0.33 |
| Línea base · PyTorch FP32 | 0.9123 | 0.0 | 53.92 | 170.8 | 170.80 / 156.48 / 214.27 | 1.0 | 268.8 | 1.0 | 511.2 | 751.0 | 0.338 |
| Cascada L4-H256 INT8 -> DistilBERT (u=0.00) | 0.913 | 0.07 | 1.84 | 3.83 | 7.47 / 3.83 / 3.70 | 44.6 | 12.1 | 22.2 | 411.1 | 651.0 | 0.984 |
| Cascada L4-H256 INT8 -> DistilBERT (u=0.00) | 0.913 | 0.07 | 1.82 | 3.82 | 3.82 / 3.69 / 3.85 | 44.71 | 12.1 | 22.2 | 411.1 | 652.0 | 0.042 |
| Cascada L4-H256 INT8 -> DistilBERT (u=0.00) | 0.913 | 0.07 | 2.1 | 15.16 | 15.16 / 5.84 / 32.21 | 11.27 | 12.1 | 22.2 | 411.1 | 648.0 | 1.739 |
| Cascada L4-H256 INT8 -> DistilBERT (u=0.00) | 0.913 | 0.07 | 1.86 | 3.7 | 3.61 / 3.75 / 3.70 | 46.16 | 12.1 | 22.2 | 411.1 | 651.0 | 0.038 |


## Destilación

| estudiante | acc_val | parametros_M | epocas | segundos |
|---|---|---|---|---|
| mini | 0.9342 | 11.19 | 17.0 | 114.5 |
| small | 0.9392 | 28.8 | 12.0 | 184.4 |
| tiny | 0.9222 | 4.4 | 18.0 | 76.7 |


## Paridad

```
{
 "tokenizer_ids_identicos": 1.0,
 "distilbert_fp32_vs_pytorch_base": 1.0,
 "distilbert_int8_vs_pytorch_base": 0.9930209371884346,
 "small_int8_vs_pytorch_base": 0.9481555333998006,
 "mini_fp32_vs_pytorch_base": 0.9391824526420738,
 "mini_int8_vs_pytorch_base": 0.9401794616151545,
 "tiny_int8_vs_pytorch_base": 0.9272183449651047,
 "mini_fp32_vs_pytorch_mini": 1.0,
 "mini_int8_vs_pytorch_mini": 0.996011964107677
}
```


## Cascadas (umbral elegido en validación, confirmado en test)

| estudiante | umbral | pct_nube_val | acc_local_val | cumple_tope_nube_en_val | pct_nube_test | acc_local_test | acc_nube_derivadas_test | acc_sistema_test | cumple |
|---|---|---|---|---|---|---|---|---|---|
| small_int8 | 0.0 | 0.0 | 0.9402 | True | 0.0 | 0.9231 |  | 0.9231 | True |
| mini_int8 | 0.0 | 0.0 | 0.9352 | True | 0.0 | 0.9136 |  | 0.9136 | True |
| tiny_int8 | 0.24 | 0.011 | 0.9304 | True | 0.0071 | 0.9045 | 0.4545 | 0.9013 | True |


## Tabla de umbrales en test · mini_int8

| umbral | pct_nube | acc_local_aceptadas | acc_nube_en_derivadas | acc_sistema |
|---|---|---|---|---|
| 0.0 | 0.0 | 0.9136 |  | 0.9136 |
| 0.05 | 0.0 | 0.9136 |  | 0.9136 |
| 0.1 | 0.0003 | 0.9139 | 0.0 | 0.9136 |
| 0.15 | 0.001 | 0.9145 | 0.3333 | 0.914 |
| 0.2 | 0.0026 | 0.916 | 0.5 | 0.9149 |
| 0.25 | 0.0065 | 0.9193 | 0.5 | 0.9166 |
| 0.3 | 0.0143 | 0.9233 | 0.5227 | 0.9175 |
| 0.35 | 0.0205 | 0.9264 | 0.5714 | 0.9192 |
| 0.4 | 0.0292 | 0.9298 | 0.6111 | 0.9205 |
| 0.45 | 0.038 | 0.9352 | 0.6239 | 0.9234 |
| 0.5 | 0.0523 | 0.9424 | 0.559 | 0.9224 |
| 0.55 | 0.0656 | 0.9475 | 0.5842 | 0.9237 |
| 0.6 | 0.0795 | 0.9541 | 0.5633 | 0.9231 |
| 0.65 | 0.0896 | 0.9561 | 0.5688 | 0.9214 |
| 0.7 | 0.1055 | 0.9608 | 0.5631 | 0.9188 |
| 0.75 | 0.1201 | 0.9627 | 0.5757 | 0.9162 |
| 0.8 | 0.1425 | 0.9674 | 0.6059 | 0.9159 |
| 0.85 | 0.188 | 0.9748 | 0.6528 | 0.9143 |
| 0.9 | 0.3049 | 0.9879 | 0.7401 | 0.9123 |
| 0.95 | 0.6513 | 0.9981 | 0.8664 | 0.9123 |
| 1.0 | 1.0 |  | 0.9123 | 0.9123 |


## Latencia de punta a punta estimada

| telefono | Le_p50_telefono_ms | Le_p95_telefono_ms | fraccion_local | E[lat]_ms | p95_derivadas_ms |
|---|---|---|---|---|---|
| 3GB | 5.2 | 10.7 | 1.0 | 5.2 | 310.7 |
| 2GB | 7.0 | 14.2 | 1.0 | 7.0 | 314.2 |


## Peores intenciones (sistema en cascada)

| intencion | recall |
|---|---|
| why_verify_identity | 0.675 |
| balance_not_updated_after_bank_transfer | 0.7 |
| declined_transfer | 0.725 |
| pending_transfer | 0.8 |
| pin_blocked | 0.825 |
| top_up_reverted | 0.825 |
| card_acceptance | 0.825 |
| compromised_card | 0.825 |


## Contra presupuestos originales y nuevos

| variante | tamano_mb | mem_inc_mb | p95_colab_ms | acc_sistema | pct_nube | p95_telefono_3GB_ms | p95_telefono_2GB_ms | original_3GB_30MB | nuevo_2GB_15MB |
|---|---|---|---|---|---|---|---|---|---|
| DistilBERT · ONNX FP32 | 268.9 | 554.1 | 69.34 | 0.9123 | 0.0 | 208.0 | 277.4 | False | False |
| DistilBERT · ONNX INT8 dinámico | 68.1 | 264.3 | 49.02 | 0.9101 | 0.0 | 147.1 | 196.1 | False | False |
| DistilBERT · poda 50% no estructurada | 268.8 | 507.2 | 163.6 | 0.8747 | 0.0 | 490.8 | 654.4 | False | False |
| DistilBERT · 4 de 6 capas | 212.1 | 458.3 | 90.19 | 0.7753 | 0.0 | 270.6 | 360.8 | False | False |
| Estudiante L4-H512 · destilado + ONNX INT8 | 29.7 | 161.4 | 9.84 | 0.9231 | 0.0 | 29.5 | 39.4 | False | False |
| Estudiante L4-H256 · destilado + ONNX FP32 | 45.6 | 142.3 | 4.63 | 0.9123 | 0.0 | 13.9 | 18.5 | False | False |
| Estudiante L4-H256 · destilado + ONNX INT8 | 12.1 | 104.3 | 3.56 | 0.9136 | 0.0 | 10.7 | 14.2 | True | False |
| Estudiante L2-H128 · destilado + ONNX INT8 | 5.2 | 73.5 | 1.12 | 0.9013 | 0.007 | 3.4 | 4.5 | True | True |
| TF-IDF + LogReg (referencia) | 15.1 | 177.5 | 6.75 | 0.8938 | 0.0 | 20.2 | 27.0 | False | False |
| Línea base · PyTorch FP32 | 268.8 | 511.2 | 170.8 | 0.9123 | 0.0 | 512.4 | 683.2 | False | False |


## Predicciones de la tarea 2 contra lo medido

| tecnica | p95_pred | p95_medido | tam_pred | tam_medido | acc_pred | acc_medida |
|---|---|---|---|---|---|---|
| ONNX Runtime FP32 (DistilBERT) | 105.32 | 69.34 | 269.0 | 268.9 | 0.9123 | 0.9123 |
| ONNX Runtime INT8 dinámico (DistilBERT) | 68.45 | 49.02 | 68.0 | 68.1 | 0.9073 | 0.9101 |
| Poda 50% no estructurada (sin reentrenar) | 136.91 | 163.6 | 269.0 | 268.8 | 0.8923 | 0.8747 |
| Quitar 2 de 6 capas (sin reentrenar) | 97.79 | 90.19 | 212.0 | 212.1 | 0.6 | 0.7753 |
| Estudiante L4-H512 destilado + ONNX INT8 | 27.38 | 9.84 | 30.0 | 29.7 | 0.915 | 0.9231 |
| Estudiante L4-H256 destilado + ONNX INT8 | 17.11 | 3.56 | 12.0 | 12.1 | 0.895 | 0.913 |
| Estudiante L2-H128 destilado + ONNX INT8 | 11.41 | 1.12 | 5.0 | 5.2 | 0.84 | 0.9 |
| TF-IDF + LogReg (referencia del notebook) | 0.6 | 6.75 | 15.0 | 15.1 | 0.87 | 0.8938 |
