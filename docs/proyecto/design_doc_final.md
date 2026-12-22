# Proyecto integrador · Track C · El clasificador de intenciones de Aurora, en el teléfono

**Anexos:** tarea 1 (hoja de presupuestos, design doc, ADR-001, ADR-002) · tarea 2 (análisis de la línea base) · ADR-003 · plan de flota · `resumen_resultados.md` (todas las tablas del notebook C2).

## 1. Resultado en una frase

El clasificador pasa de **268.8 MB y 170.8 ms** (p95 en Colab, PyTorch FP32) a un modelo de **12.1 MB** que responde en **3.56 ms** (48x más rápido) con **91.30%** de accuracy, la misma calidad que la línea base (91.23%). Corre fuera del notebook, en el navegador de un teléfono real con ONNX Runtime Web (Motorola Moto G72: **p95 28.2 ms ≤ 39**, 91.27%), y resuelve localmente **el 100%** de las consultas, sin red. Cumple los presupuestos de tamaño, latencia, calidad del sistema y tráfico a la nube; con el cambio a 2 GB y 15 MB, excede por **4.3 MB** el presupuesto de memoria (ADR-003). No cumple dos de calidad: la accuracy local en el test y el recall de una intención.

## 2. Hoja de presupuestos: objetivo, valor medido y si cumple

Harness oficial c-1.0 (sha `25b868f8154c`), Colab CPU (Xeon @ 2.20 GHz, 2 hilos), línea base remedida en la misma sesión. "Vigente" = después del cambio de requisitos (ADR-003).

| # | Presupuesto | Tarea 1 | Vigente | Línea base | **Final (4×256 INT8)** | ¿Cumple? |
|---|---|---|---|---|---|---|
| 1a | Tokenizer + modelo p95, **teléfono** | ≤ 39 ms | = | no cabe | **28.2 ms** medido en un Moto G72 (Chrome, WASM, 1 hilo); k = 7.9 | Sí (margen 1.4x) |
| 1b | Tokenizer + modelo p95, Colab | ≤ 13 ms | **≤ 9.75 ms** | 170.8 ms | **3.56 ms** | Sí |
| 2 | Latencia de las derivadas p95 | ≤ 800 ms | = | — | ~311 ms (red supuesta de 300 ms) | Sí (estimado) |
| 5 | Costo de la nube | ≤ 300 USD/mes | = | — | 292 USD/mes, 0% derivado | Sí |
| 6 | Costo por actualización de la flota | ≤ 3,060 USD | **≤ 1,530 USD** | 27,418 USD | **1,234 USD** | Sí |
| 7 | Memoria incremental | ≤ 150 MB | **≤ 100 MB** | 511 MB | **104.3 MB** | Sí la original; **No la vigente (+4%)** |
| 8 | Accuracy del sistema | ≥ 90% | = | 91.23% | **91.30%** | Sí |
| 8a | Accuracy local en lo que se queda | ≥ 93% | = | — | 93.5% en validación · **91.4% en test** | **No en test** |
| 8b | Recall mínimo por intención | ≥ 70% | = | — | 67.5% (`why_verify_identity`); las otras 76 ≥ 70% | **No (1 de 77)** |
| 9 | Tráfico a la nube | ≤ 15% | = | — | **0%** | Sí |
| 10 | Respuesta final sin red | ≥ 85% | = | — | **100%** | Sí |
| 11 | Tamaño (modelo + tokenizer) | ≤ 30 MB | **≤ 15 MB** | 268.8 MB | **12.1 MB** | Sí |
| 12-13 | Flota: rollout y retiro | 24 h | = | — | Implementado (manifiesto, cubetas, sha256, kill switch); no medido a escala | Parcial |

## 3. Diagnóstico: dónde estaba el cuello y qué lo movió

La tarea 2 mostró dos brechas de ~10x, en tamaño (9x) y en latencia (10.5x), y que el tamaño decidía la palanca: el 36% de DistilBERT son embeddings, así que la precisión numérica no alcanza. La frontera medida (en la misma sesión; aceleración contra la línea base de 170.8 ms):

| Variante | Accuracy | p95 Colab | Aceleración | Tamaño | Mem. incr. | Qué mostró |
|---|---|---|---|---|---|---|
| Línea base PyTorch FP32 | 91.23% | 170.8 ms | 1.0x | 268.8 MB | 511 MB | El punto de partida |
| DistilBERT ONNX FP32 | 91.23% | 69.3 ms | 2.5x | 268.9 MB | 554 MB | Solo el runtime (fusión de operadores) compra 2.5x, con la misma calidad |
| DistilBERT ONNX INT8 | 91.01% | 49.0 ms | 3.5x | 68.1 MB | 264 MB | Casi sin pérdida, pero 2.3x el límite de 30 MB |
| Estudiante 4×512 INT8 | 92.31% | 9.8 ms | 17x | 29.7 MB | 161 MB | Cabía en 30 MB sin margen; no cabe en 15 |
| Estudiante 4×256 ONNX FP32 | 91.23% | 4.6 ms | 37x | 45.6 MB | 142 MB | Aísla el efecto de INT8 sobre el estudiante: ÷3.8 de tamaño, 1.3x de velocidad |
| **Estudiante 4×256 INT8 (elegido)** | **91.30%** | **3.56 ms** | **48x** | **12.1 MB** | **104 MB** | **Destilación + INT8 + ONNX: en la frontera** |
| Estudiante 2×128 INT8 | 90.00% | 1.1 ms | 152x | 5.2 MB | 74 MB | Cumple todo, pero sin margen de calidad (+0.0 puntos) |
| Cascada 4×256 → DistilBERT (u = 0) | 91.30% | 3.7 ms (sin red) | 46x | 12.1 MB en el teléfono | — | Con el umbral de la regla, 0% va a la nube |
| TF-IDF + LogReg (referencia) | 89.38% | 6.8 ms | 25x | 15.1 MB | 178 MB | Bajo el 90%: el transformer compra ~2 puntos |

**La destilación rindió más de lo predicho.** En la tarea 2 predije, para el 4×256, ~8x de aceleración y 89.5% de accuracy; medí 48x y 91.3%. Fallé por dos razones: el overhead de PyTorch pesaba más de lo estimado (ONNX solo, sin cambiar el modelo, ya da 2.5x) y el profesor transfirió casi toda su calidad. El 2×128 se predijo en 84% y llegó a 90.0%.

**Paridad** (`paridad.json`): tokenizer ligero contra `AutoTokenizer`, 100% de ids iguales; ONNX FP32 contra PyTorch, 100% de predicciones iguales; INT8 contra FP32 del mismo estudiante, 99.6% (ese es el costo de cuantizar, no un error). **En el navegador** (`web/`, Edge con ONNX Runtime Web 1.31.1 en WASM, mismo método que el harness: 500 consultas, 3 corridas, 3,080 de prueba): sha256 verificado contra el manifiesto, ids del tokenizer 100%, predicción igual a Python 99.7%, p95 3.55 ms (4.00 / 3.47 / 3.55) y accuracy 91.27%. **En un teléfono real**, publicado en GitHub Pages: Motorola Moto G72 (8 núcleos, 6 GB), Chrome, 1 hilo de WASM, con p95 de **28.23 ms** (corridas 28.52 / 28.23 / 27.95), p50 de 13.3 ms, accuracy de 91.27% y paridad de ids del 100% (`resultados/proyecto/navegador/`).

## 4. La cascada: el umbral elegido con datos

Regla fijada en ADR-001 antes de medir: el umbral más bajo con accuracy local ≥ 93% **en validación** (1,003 consultas separadas del train). El estudiante solo ya da 93.5% en validación, así que la regla eligió **u = 0**: nada va a la nube. En el test (tabla completa en `cascada_umbrales_test.csv`):

| Umbral | % a la nube | Acc. local en lo que se queda | Acc. de la nube en las derivadas | Acc. del sistema |
|---|---|---|---|---|
| **0.00 (elegido por la regla)** | **0%** | **91.4%** | — | **91.4%** |
| 0.45 | 3.8% | 93.5% | 62.4% | 92.3% |
| 0.80 | 14.3% | 96.7% | 60.6% | 91.6% |

* **La validación salió más fácil que el test:** 93.5% contra 91.4%. Viene del train, que se parece más a sí mismo que al test. Por eso #8a falla en test aunque la regla se cumplió. No se movió el umbral mirando el test.
* **El supuesto S8 era optimista:** la nube acierta 56-65% en las derivadas, no 75%. Las consultas difíciles lo son también para el modelo grande. Por eso la cascada sube el sistema poco: máximo +0.9 puntos, con u ≈ 0.45.
* **Latencia de punta a punta** (clase 5): E[lat] = Le + (1 − f)·Lc = 5.2 ms (p50) en el teléfono de 3 GB, porque f = 1. Una derivada pagaría ~311 ms en p95.

## 5. El cambio de requisitos (2 GB, ≤ 15 MB)

Ver ADR-003. El 4×512 queda fuera (29.7 MB > 15) y el 4×256 pasa a ser la única opción con margen de calidad. Cumple tamaño (12.1 MB) y latencia (28.2 ms en un G72), pero mide 104.3 MB de memoria contra 100, y en un teléfono de 2 GB, más lento, la latencia queda en riesgo (k medido 7.9). El único que cumple todo, el 2×128, queda en el límite de calidad (90.0%). Se decide el 4×256, con el 2×128 preparado en el manifiesto para el segmento de 2 GB si en el canary la memoria pasa de 100 MB o el p95 de 39 ms.

## 6. Lo que intentamos y no funcionó (con el número que lo descartó)

| Intento | Qué esperábamos (tarea 2) | Qué medimos | Por qué se descartó |
|---|---|---|---|
| Poda no estructurada al 50%, sin reentrenar | 1x, mismo tamaño, −2 puntos | 1.04x, 268.8 MB, −3.8 puntos | Ceros en matrices densas: el runtime multiplica igual. Ni tamaño ni latencia |
| Quitar 2 de 6 capas, sin reentrenar | 1.4x, 212 MB, ~60% | 1.9x, 212.1 MB, 77.5% | Pierde 13.7 puntos y sigue pesando 212 MB: no se recorta, se destila |
| DistilBERT ONNX INT8 | 2x, 68 MB, −0.5 puntos | 3.5x, 68.1 MB, −0.2 puntos | El tamaño: 68 MB > 30 (y > 15) |
| Estudiante 4×512 INT8 | ~30 MB, 91.5% | 29.7 MB, 92.3% | Cabía en 30 MB sin margen; con 15 MB, no cabe |
| Estudiante 2×128 INT8 | ~5 MB, 84% | 5.2 MB, 90.0% | Cumple, pero sin margen de calidad: cualquier deriva lo deja bajo 90% |
| TF-IDF + LogReg | 87%, 0.6 ms | 89.4%, 6.8 ms | Bajo el 90%. Fue la peor predicción: el overhead de scikit-learn por llamada es 11x lo estimado |
| Medir la línea base sin ruido | dispersión ≤ 15% | 34-47% en 3 mediciones (p95 de 137 a 171 ms) | La CPU de Colab es compartida: se repitió, se dejaron todas las filas y se compara con la de la misma sesión. El p50 fue estable (53-55 ms) |

## 7. ¿Qué pasaría si…? Tres números nuestros

**(1) El factor teléfono/Colab k.** *Medido:* p95 de 3.56 ms en Colab y de 28.23 ms en un Moto G72, la misma página y el mismo método: **k = 7.9**, no el 3 que supuso la tarea 1 (S3). Hay dos causas: el navegador corre con 1 hilo de WASM, porque GitHub Pages no permite el aislamiento que necesitan los hilos, mientras que Colab usa 2 hilos nativos; y la CPU del teléfono es más débil. *Predicción:* el 4×256 cumple los 39 ms mientras k ≤ 39 / 3.56 ≈ **11**, es decir, en un teléfono hasta ~1.4x más lento que el G72. Un Android de 2-3 GB, más lento que un G72 de gama media, probablemente lo pase (~2x → ~56 ms). El 2×128 (1.12 ms × 7.9 ≈ 9 ms) aguanta un teléfono 4x más lento. Por eso el canary del segmento de 2 GB mide también el p95 (ADR-003). Con DistilBERT INT8, 49 ms × 7.9 ≈ 390 ms: imposible.

**(2) La fracción que va a la nube.** *Medido:* 0% con u = 0. *Predicción:* si Aurora lanza un producto y el 20% de las consultas son intenciones que el modelo no conoce, **con u = 0 ninguna sale del teléfono**: se responden con una intención equivocada y el sistema cae a ~0.8 × 91.3 ≈ **73%**. El % a la nube sigue en 0, así que la alerta "% a la nube > 15%" **no se dispara**. Con u = 0.45, ~90% de esas consultas tendrían baja confianza: % a la nube ≈ 0.8 × 3.8 + 0.2 × 90 ≈ **21%**, y la alerta saltaría el primer día. Lección: un umbral de 0 apaga la cascada como sensor. La próxima versión de la regla agrega un umbral mínimo (0.45: +0.9 puntos con 3.8% de nube) y se vigila además el histograma de confianza.

**(3) El tamaño como costo de distribución.** *Medido:* paquete de 12.1 MB. *Predicción:* una actualización completa cuesta 1.2M × 12.1 MB × 0.085 USD/GB ≈ **1,234 USD**. Si Aurora actualiza cada mes en vez de cada trimestre, son ≈ 14,800 USD al año, **4.2 veces el cómputo de la nube** (3,504 USD al año). Con DistilBERT INT8 serían 6,946 USD por actualización, y con la línea base 27,418. A este volumen, cada MB pesa más en la factura que cada milisegundo.

## 8. Cómo reproducir y límites

**Reproducir:** notebook C2. Las partes 0-1 corren en GPU T4 (destilar tarda 1-3 min por estudiante); las partes 2-6 en CPU, con todo guardado en Drive. Para medir en un teléfono, descomprimir `web_export.zip` en `web/` y publicar la carpeta en GitHub Pages.

**Límites declarados:**
1. El teléfono medido es de gama media (Moto G72, 6 GB), no el de gama baja del enunciado (3 GB y luego 2 GB). Por eso la latencia en el teléfono objetivo sigue siendo una predicción (punto 7.1).
2. Los p95 de las variantes grandes varían 30-99% entre corridas en Colab; las conclusiones se apoyan en factores de 2x o más.
3. La memoria se midió como RSS del proceso Python del harness, no en el runtime del teléfono.
4. La red de las derivadas (300 ms) es un supuesto, no una medición.
