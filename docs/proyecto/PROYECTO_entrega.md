# Proyecto integrador · Track C · El clasificador de intenciones de Aurora, en el teléfono

**Curso:** Optimizar y escalar sistemas de IA (edge y cloud) · **Profesor:** Carlos Ochoa  
**Estudiante:** Edwin Santiago Puco Zapata · **Repositorio:** https://github.com/edwinpuco/aurora-track-c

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

<div class="salto"></div>

<div class="marca">Proyecto · ADR del cambio de requisitos</div>

## ADR-003: Cambio de requisitos: teléfono de 2 GB y modelo ≤ 15 MB

**Contexto y fuerzas:** el enunciado baja el teléfono objetivo a **2 GB de RAM** y el modelo a **≤ 15 MB**. Eso actualiza cuatro filas de la hoja de presupuestos:
* **#11 tamaño:** de 30 a **15 MB**.
* **#7 memoria incremental:** de 150 a **100 MB**. Con 2 GB, la app tiene ~200-300 MB antes de que Android la cierre (supuesto S7, escalado).
* **#1b latencia en Colab:** de 13 a **9.75 ms**. Un teléfono de 2 GB es más lento: k pasa de 3 a 4 (supuesto S3), y 39 ms / 4 = 9.75 ms.
* **#6 costo por versión:** de 3,060 a **1,530 USD**.

La calidad (≥ 90%), la nube (≤ 15%) y el p95 en el teléfono (≤ 50 ms) no cambian. Así quedan las variantes medidas contra los presupuestos vigentes:

| Variante | Tamaño (≤ 15) | p95 Colab (≤ 9.75) | Memoria (≤ 100) | Sistema (≥ 90%) | ¿Cumple? |
|---|---|---|---|---|---|
| DistilBERT ONNX INT8 | 68.1 MB ✗ | 49.0 ms ✗ | 264 MB ✗ | 91.0% | No |
| Estudiante 4×512 INT8 (el respaldo de ADR-002) | 29.7 MB ✗ | 9.84 ms ✗ | 161 MB ✗ | 92.3% | No |
| **Estudiante 4×256 INT8** | **12.1 MB ✔** | **3.56 ms ✔** | **104.3 MB ✗ (+4.3)** | **91.3% ✔ (+1.3 puntos)** | Todo menos memoria |
| Estudiante 2×128 INT8 | 5.2 MB ✔ | 1.12 ms ✔ | 73.5 MB ✔ | 90.0% local / 90.1% en cascada ✔ (+0.1 puntos) | Sí, sin margen de calidad |

**Decisión:** se mantiene el **estudiante 4×256 INT8 en todos los teléfonos**, y cambia la regla de selección de ADR-002. El número que lo justifica es el margen de cada variante. El 4×256 excede en 4.3 MB (4%) un presupuesto de memoria que nosotros derivamos con un factor 2x de seguridad (S7). El 2×128 cumple la memoria, pero deja **0.1 puntos** sobre el 90%, que es un requisito del negocio: cualquier deriva lo pondría debajo. Preferimos consumir margen de un presupuesto propio antes que de un requisito.
1. **La regla de ADR-002 ya no aplica.** Decía "si falta calidad, subir al 4×512", y el 4×512 no cabe en 15 MB. La nueva regla, en orden: (a) mejor destilación del mismo tamaño; (b) recortar el vocabulario, porque el 70% del estudiante son embeddings; (c) más tráfico a la nube, con aprobación del negocio.
2. **El manifiesto agrega un segmento `ram_gb ≤ 2`.** El canary del 1% en ese segmento mide la memoria de la sesión, el p95 y los cierres de la app. Si la memoria pasa de 100 MB **o el p95 pasa de 39 ms**, ese segmento recibe el **2×128**, ya exportado (5.2 MB), sin publicar una app nueva. El p95 importa porque el k medido en un teléfono real es **7.9**, no 3-4: el 4×256 dio 28.2 ms en un Moto G72 de gama media, así que un teléfono de 2 GB ~1.4x más lento ya pasaría los 39 ms. El 2×128 daría ~9 ms.

**Alternativas descartadas:**
* **El 4×512 en INT4:** ~15 MB, en el límite. Además, la CPU del teléfono no tiene kernels INT4, así que sería más lento que INT8.
* **El 4×512 con el vocabulario recortado** (30,522 → ~8,000 tokens): ~17 M parámetros, ≈ 17 MB en INT8. Sigue sin caber.
* **El 2×128 para todos:** cumple la memoria, pero con +0.1 puntos de margen de calidad, contra +1.3 del 4×256.
* **Los teléfonos de 2 GB en modo solo nube:** perderían el funcionamiento sin red y la latencia de ms, que son la razón del diseño (ADR-001).

**Consecuencias:**
* **Mejora el costo de distribución:** 1,234 USD por versión, contra 1,530 de tope y 3,060 con 30 MB.
* **Se pierde el respaldo de ancho:** la calidad local queda atada a lo que rinda la destilación en 11 M parámetros.
* **Quedan abiertos dos riesgos medidos:** la memoria está 4% sobre el presupuesto (medida como RSS de Python), y al p95 le queda un margen de 1.4x en un teléfono de gama media (28.2 ms contra 39 ms). Los dos se miden en el canary de 2 GB, con el 2×128 como salida ya preparada.
* **Se vigila por segmento de RAM:** p95, memoria, cierres de la app y % derivado a la nube. Los dos segmentos usan el mismo modelo, así que deberían dar el mismo % a la nube; si difieren, algo del runtime cambia la salida.

<div class="salto"></div>

# Plan de flota · el clasificador de intenciones en 1.2 millones de teléfonos

**Principio (S5):** en la nube hay un modelo en producción; en el borde hay miles de copias, con versiones viejas que conviven con las nuevas. El modelo **no viaja dentro de la app**: se baja aparte, según un manifiesto, y se puede cambiar o apagar sin pasar por la tienda. Implementado en `web/app.js` (lectura del manifiesto, cubeta, sha256, kill switch) y `web/sw.js` (caché sin conexión).

## 1. Versiones

* **Versión del modelo ≠ versión de la app.** `MAJOR.MINOR.PATCH`: MAJOR cambia el contrato de entrada o salida (tokenizer, número o orden de intenciones); MINOR, un modelo reentrenado o un umbral nuevo; PATCH, una reexportación sin cambio de pesos.
* **Cada versión es un paquete inmutable** en el CDN: `modelos/<versión>/model.onnx` + `tokenizer.json`, cada archivo con su sha256 en el manifiesto. Nunca se sobrescribe una ruta publicada.
* **El manifiesto** (`manifest.json`, generado por el notebook C2) declara: `estable`, `candidata`, `porcentaje_candidata`, `kill_switch`, `modo_si_falla` y, por versión, archivos, hashes, tamaño, **umbral de la cascada**, clases y las métricas del harness con su `harness_sha`. Desde ADR-003 se agrega el segmento `ram_gb ≤ 2`: si su canary mide más de 100 MB de memoria, ese segmento recibe el estudiante 2×128 (5.2 MB) en lugar del 4×256.

## 2. Despliegue escalonado

| Etapa | Teléfonos | Duración mínima | Gate para pasar a la siguiente (contra la versión estable en la misma ventana) |
|---|---|---|---|
| 0 · Shadow en la nube | 0% (la candidata corre en el servidor sobre las consultas derivadas) | 48 h | Coincidencia con la estable ≥ 95% en las derivadas; ninguna intención con caída de recall > 5 puntos en el set dorado |
| 1 · Canary | 1% | 24 h | Errores al cargar < 0.1%; p95 ≤ 50 ms en cada segmento de RAM; % a la nube ≤ estable + 2 puntos |
| 2 | 10% | 24 h | Lo mismo, con muestra ≥ 20,000 consultas; cierres de la app no mayores que con la estable |
| 3 | 50% | 24 h | Lo mismo |
| 4 · Estable | 100% | — | La candidata pasa a `estable`; la anterior queda publicada 90 días para rollback y teléfonos sin actualizar |

* **Quién recibe la candidata:** `sha256(id_dispositivo) mod 100 < porcentaje`. Es estable por dispositivo (no "salta" entre versiones) y aleatoria respecto del usuario.
* **Regla fijada antes** (S6): las métricas, los umbrales y el tamaño mínimo de muestra se escriben antes del rollout. No se mira cada hora para "parar cuando se ve bien".
* **Descarga por Wi-Fi** y en segundo plano; con datos móviles solo si el teléfono no tiene ningún modelo (primera instalación).

## 3. Retirar una versión mala

| Situación | Acción en el manifiesto | Efecto en el teléfono |
|---|---|---|
| La candidata falla un gate | `porcentaje_candidata = 0` | Vuelve a la estable, que ya está en caché: sin descarga |
| La estable falla (p. ej. cambió el comportamiento del runtime en un fabricante) | `estable = <versión anterior>` | Usa la versión anterior desde la caché o la baja |
| Falla grave o desconocida | `kill_switch = true` (global o por segmento) | **Modo solo nube**: todas las consultas a la nube y, sin red, el aviso y el reintento. La app sigue funcionando |
| Archivo alterado o corrupto | (automático) sha256 no coincide | Se descarta y se sigue con la versión en caché |

Objetivo [#12]: ≥ 95% de los teléfonos activos fuera de la versión mala en ≤ 24 h. La app consulta el manifiesto al abrir y cada 6 h, siempre de la red primero (`sw.js`).

**Compatibilidad con versiones viejas:** el servicio de la nube recibe `version_local` en cada consulta derivada y acepta cualquier MAJOR publicado en los últimos 12 meses. Un cambio de MAJOR (por ejemplo, 77 → 80 intenciones) se publica primero en la nube y después en el teléfono.

## 4. Telemetría (observar sin ver los datos)

* **Qué se envía:** contadores e histogramas agregados por **versión × segmento de RAM × modelo de teléfono**: consultas, % a la nube, consultas dudosas sin red, histograma de confianza (10 bins), histograma de latencia (≤ 5, 10, 20, 50, 100, 200, > 200 ms), errores al cargar la sesión y cierres. Es lo que muestra la sección "Telemetría" de la página.
* **Qué no se envía nunca:** el texto de la consulta ni los ids del tokenizer. Las consultas derivadas sí llegan a la nube (es su función), bajo la política de datos de Aurora.
* **Cuándo:** un lote diario por Wi-Fi, más un evento inmediato si la sesión no carga.
* **Alertas:** % a la nube de una versión > 15% durante 6 h; p95 > 50 ms en un segmento durante 24 h; errores de carga > 0.5%; la distribución de confianza se mueve (PSI > 0.25 contra la semana anterior: una señal para investigar, no una orden de reentrenar). Cada alerta tiene su runbook: qué mirar primero y cuándo usar el kill switch.

## 5. Costo de operar la flota

1.2M × 12.1 MB × 0.085 USD/GB ≈ **1,234 USD por actualización**; con una al trimestre, ≈ 4,936 USD al año, más que el cómputo en la nube (≈ 3,500 USD al año). El tamaño es un presupuesto de costo.

<div class="salto"></div>

# Anexo A · Gráficas del proyecto

**Frontera de Pareto** (todas las variantes, medidas con el harness en Colab CPU):

![](pareto.png)

**Cascada:** accuracy y % a la nube por umbral, en validación y en test:

![](cascada.png)

<div class="salto"></div>

# Anexo B · El modelo corriendo en el navegador

Página `web/` en Microsoft Edge con ONNX Runtime Web (WASM): versión, verificación del sha256 y benchmark con el mismo método que el harness.

<img src="navegador_rec.png" style="max-height:240mm">

<div class="salto"></div>

# Anexo B (cont.) · En un teléfono real

La misma página, publicada en GitHub Pages (https://edwinpuco.github.io/aurora-track-c/) y abierta en un **Motorola Moto G72** (8 núcleos, 6 GB de RAM, Chrome, WASM con 1 hilo): p95 de **28.23 ms** (≤ 39 ms), k medido de 7.9, accuracy de 91.27% en las 3,080 consultas y paridad de ids del 100%.

<img src="telefono.png" style="max-height:225mm;display:block;margin:auto">

<div class="salto"></div>

<div class="chico"></div>

# Anexo C · Tarea 1 · Diseño del sistema

**Caso:** Aurora · buscador de ayuda de la app, 77 intenciones (Banking77)

**Contenido:** 1 · Hoja de presupuestos · 2 · Design doc (2 páginas, más el diagrama) · 3 · ADR-001: cascada teléfono → nube · 4 · ADR-002: modelo y runtime en el teléfono

# 1 · Hoja de presupuestos

**Sistema:** el clasificador de intenciones del buscador de ayuda de la app de Aurora (77 intenciones, Banking77): el modelo corre en el teléfono y las consultas dudosas van a un modelo en la nube.
**Método:** sizing en una servilleta de la clase 1 (diapositivas 16-17): supuestos → QPS promedio y pico → réplicas al 60% de utilización con N+1 → costo mensual y por millón → dónde está el dinero y dónde el riesgo de latencia. Además: ley de Little, utilización M/M/1 y órdenes de magnitud.

## 1.1 Sizing en una servilleta

**Requisitos (enunciado):** 1.2 millones de instalaciones · ~2 millones de consultas al mes · la mitad de los clientes con Android de gama baja (3 GB de RAM, 4 núcleos) · p95 ≤ 50 ms en el teléfono · sin conexión para las consultas comunes · modelo ≤ 30 MB · accuracy ≥ 90% · a la nube ≤ 15% del tráfico · actualizar y retirar versiones sin publicar la app.

**Supuestos (S1-S11, detalle en 1.3):** pico = 8× el promedio (S1) · DistilBERT en la nube: 20 ms por consulta en 1 vCPU (S2) · réplica de 4 vCPU a 0.20 USD/h (S5) · CDN a 0.085 USD/GB (S6) · red móvil p95 ~400 ms (S4) · el teléfono es ~3× más lento que Colab (S3).

| Paso | Cálculo | Resultado |
|---|---|---|
| Consultas al día | 2,000,000 / 30 | ~66,700 |
| QPS promedio → pico (todo el sistema) | 66,700 / 86,400 × 8 | ~0.77 → **~6.2 QPS** |
| QPS pico que llega a la nube (≤ 15%) | 6.2 × 0.15 | **~0.93 QPS** |
| Capacidad por réplica al 60% | (4 vCPU / 0.020 s) × 0.6 | ~120 QPS |
| Réplicas con N+1 | ⌈0.93 / 120⌉ + 1 = 1 + 1 | **2** (por disponibilidad, no por carga) |
| Concurrencia en la nube (Little) | L = λ · W = 0.93 × 0.020 s | ~0.02 consultas en vuelo |
| Utilización real en el pico | 0.93 / (4 / 0.020) | **< 1%** → W/S = 1/(1−0.005) ≈ 1: sin cola |
| Costo mensual de la nube | 2 × 0.20 USD × 730 h | **~292 USD** |
| Costo por millón de consultas derivadas | 292 / 300,000 × 1M | ~970 USD |
| Costo por millón de consultas del sistema | 292 / 2,000,000 × 1M | **~146 USD** |
| Cómputo en el teléfono | lo paga el dispositivo del cliente | 0 USD |
| Distribuir el modelo a la flota (por versión) | 1.2M × 30 MB = 36 TB × 0.085 USD/GB | **~3,060 USD** |

**¿Dónde está el dinero?** No en el cómputo: la nube cuesta ~292 USD al mes y casi todo es capacidad ociosa (pagas capacidad, no uso: con < 1% de utilización, cada predicción cuesta cientos de veces más que al 60%). El dinero está en **distribuir el modelo**: cada versión que baja toda la flota cuesta ~3,060 USD con 30 MB (~100 USD por MB). Con 4 versiones al año son ~12,200 USD, frente a ~3,500 USD al año de nube. **El tamaño es costo**, no solo una restricción de la tienda de apps.

**¿Y el riesgo de latencia?** En dos lugares: (1) **la CPU del teléfono** en el 85% de las consultas que se resuelven ahí: DistilBERT tarda ~10-50 ms en un servidor (clase 1) y un Android de gama baja es ~3× más lento (S3), así que no cabe en 39 ms; (2) **la red móvil** en el ≤ 15% que va a la nube: 400 ms en p95 (S4) solo para ir y volver. La cascada protege el p95 del 85%, no el de todas las consultas.

## 1.2 La hoja

Fuente: **Requisito** = del enunciado · **Supuesto Sn** = nuestro (lista en 1.3) · **Derivado** = calculado de otras filas.

| Presupuesto | Objetivo | De dónde sale | Cálculo |
|---|---|---|---|
| **#1 Latencia en el teléfono** (de la tecla a la intención en pantalla) | p95 ≤ **50 ms** | Requisito | Recorrido: tokenizer 3 + modelo 36 + decisión 1 + UI 3 + **margen 7** = 50 ms. El margen no se asigna (clase 1) |
| **#1a Tokenizer + modelo, en el teléfono** | p95 ≤ **39 ms** | Derivado de #1 | 3 + 36 ms. Es lo que mide `predecir` en el harness |
| **#1b Tokenizer + modelo, en Colab** (proxy medible, 2 hilos) | p95 ≤ **13 ms** | Derivado de #1a + Supuesto S3 | 39 ms / k, con k = 3. Se valida midiendo en un teléfono real |
| **#2 Latencia de las consultas que van a la nube** | p95 ≤ **800 ms**; tiempo límite 1.5 s | Supuesto S4 | 39 local + red 400 + gateway 20 + modelo 20 + UI 20 ≈ 500 ms, con margen hasta 800 ms. A los 1.5 s → respuesta local (fallback) |
| **#3 Throughput en la nube** | ≥ **1 QPS** en el pico, utilización ≤ 60% | Requisito (15%) + Supuestos S1, S2 | Servilleta: 0.77 QPS × 8 × 15% = 0.93 QPS. Una réplica da 120 QPS al 60% → sobra; **2 réplicas** por N+1 |
| **#4 Throughput en el teléfono** | ≥ 20 consultas/s por dispositivo | Derivado de #1 | 1 / 0.050 s. El cliente escribe una consulta a la vez: nunca es el cuello |
| **#5 Costo de cómputo en la nube** | ≤ **300 USD/mes** (≤ 150 USD por millón de consultas del sistema) | Supuestos S2, S5 | 2 × 0.20 × 730 = 292 USD/mes; 292 / 2M × 1M = 146 USD |
| **#6 Costo de distribuir una versión** a toda la flota | ≤ **3,060 USD** por versión | Requisito (30 MB) + Supuesto S6 | 1.2M × 30 MB × 0.085 USD/GB. Con un modelo de 12 MB: ~1,220 USD |
| **#7 Memoria en el teléfono** (incremental, con el modelo cargado) | ≤ **150 MB** | Supuesto S7 | La app tiene ~300-500 MB antes de que Android la cierre; el modelo usa como máximo la mitad. Orden de magnitud: sesión ≈ 1.5-2× el archivo + activaciones (< 5 MB con 64 tokens) |
| **#8 Calidad del sistema** (teléfono + nube) | accuracy ≥ **90%** en el test (3,080 consultas) | Requisito | Se mide con el harness del curso |
| **#8a Calidad local** en lo que el teléfono responde solo | accuracy ≥ **93%** | Derivado de #8 y #9 + Supuesto S8 | 0.85 · a + 0.15 · 0.75 ≥ 0.90 → a ≥ 0.926 → **93%** |
| **#8b Calidad por intención** | recall ≥ **70%** en cada una de las 77 | Supuesto S9 | El promedio esconde intenciones malas: se mide por segmento |
| **#9 Tráfico a la nube** | ≤ **15%** de las consultas | Requisito | Lo fija el umbral de confianza de la cascada |
| **#10 Funcionamiento sin conexión** | ≥ **85%** de las consultas con respuesta final sin red | Requisito, derivado de #9 | 1 − 15%. El resto recibe una respuesta provisional (top 3 local) |
| **#11 Tamaño de descarga** (restricción del track) | modelo + tokenizer ≤ **30 MB** | Requisito | Órdenes de magnitud: DistilBERT tiene 67.0M parámetros → FP32 268 MB, INT8 ~67 MB: **no cabe ni cuantizado**. Un modelo de 4 capas × 256 (11.2M) en INT8 ≈ 12 MB |
| **#12 Retirar una versión mala** | ≥ 95% de los teléfonos activos sin ella en ≤ **24 h** | Requisito + Supuesto S10 | La app lee el manifiesto al abrirse y cada 6 h: el rollback es cambiar el manifiesto, sin publicar app |
| **#13 Liberar una versión nueva** | 1% → 10% → 50% → 100%, ≥ 24 h por etapa | Requisito + Supuesto S10 | Gate en cada etapa: % a la nube, p95 por tipo de teléfono y errores no peores que la versión estable |

## 1.3 Supuestos

| Id | Supuesto | Cómo se verifica |
|---|---|---|
| S1 | Pico = 8× el promedio | Factor de la clase 1. Telemetría de consultas por hora |
| S2 | DistilBERT en la nube: 20 ms por consulta en 1 vCPU (64 tokens) | Orden de magnitud de la clase 1 (10-50 ms con 128 tokens). Se mide en la tarea 2 |
| S3 | Un Android de 3 GB es ~3× más lento que Colab con 2 hilos (k = 3; con 2 GB, k = 4) | Se mide en el proyecto: p95 en el teléfono / p95 en Colab |
| S4 | Red móvil en Ecuador: p95 ~400 ms de ida y vuelta a la región de nube | La clase 1 lo deja como número a medir. Telemetría de las consultas derivadas |
| S5 | Réplica de 4 vCPU a 0.20 USD/h | Precio ilustrativo de la clase 1; en la entrega final se cita el precio vigente con fecha |
| S6 | CDN a 0.085 USD/GB y toda la flota baja cada versión | Tarifa de lista; es una cota superior (Wi-Fi, deltas) |
| S7 | La app en primer plano tiene ~300-500 MB antes de que Android la cierre (3 GB) | Memoria de la sesión medida en el teléfono |
| S8 | La nube acierta ~75% en las consultas que el teléfono le manda (las difíciles) | Se mide en el test: accuracy de la nube solo en las derivadas |
| S9 | Una intención con recall < 70% no es usable | Criterio de producto |
| S10 | La app lee el manifiesto al abrirse y cada 6 h | Telemetría: % de teléfonos en cada versión por hora |
| S11 | Las consultas llegan en inglés, como Banking77 | El dataset de evaluación es el del curso |

Estos objetivos son el contrato del proyecto: la tarea 2 mide cuánto les falta y el proyecto los cumple. No se ajustan al resultado; solo cambian si cambia el enunciado (ADR-003).

<div class="salto"></div>

# 2 · Design doc: el clasificador de intenciones en el teléfono

Las referencias [#n] y Sn apuntan a la hoja de presupuestos. Las decisiones están en ADR-001 y ADR-002. El diagrama de componentes va en la sección 2.7, en página aparte.

## 2.1 Alcance

**Hace:** clasifica en una de 77 intenciones lo que el cliente escribe en el buscador de ayuda y abre el flujo de esa intención. Incluye el modelo y su runtime en el teléfono, la cascada a un modelo en la nube, la distribución de versiones del modelo (manifiesto, rollout por etapas, kill switch) y la telemetría.
**Queda fuera:** ejecutar las acciones de la cuenta (saldo, bloqueo: las hace el backend existente, con autenticación), responder en texto libre (no hay LLM), reentrenar con consultas en español y la app nativa (el proyecto usa el navegador del teléfono como dispositivo de borde).

## 2.2 Recorrido de una solicitud

| Paso | Qué pasa | p95 |
|---|---|---|
| 1 | El cliente escribe "my card hasn't arrived yet": normalizar y tokenizar (máx. 64 tokens) | 3 ms |
| 2 | Inferencia del modelo INT8 en la CPU del teléfono, batch 1 | 36 ms |
| 3 | Softmax y decisión: ¿la confianza máxima supera el umbral? | 1 ms |
| 4 | Pintar la intención y abrir el flujo (`card_arrival`) | 3 ms |
| — | Margen (no se asigna) | 7 ms |
| | **Total local: ≥ 85% de las consultas termina aquí** [#9] | **50 ms** [#1] |
| 5 | Confianza baja y con red: HTTPS al gateway (conexión reutilizada) | ~400 ms (S4) |
| 6 | Autenticación + DistilBERT en la nube | 20 + 20 ms |
| 7 | Respuesta y UI | 20 ms |
| | **Total derivada: ≤ 15% de las consultas** | **≤ 800 ms** [#2] |

En Colab, el harness mide los pasos 1 y 2 juntos: el objetivo es 39 ms / 3 = **13 ms** [#1b].

## 2.3 Patrones elegidos y su costo

| Patrón (clase 1) | Qué compra | Qué cuesta |
|---|---|---|
| **Inferencia en el dispositivo** | Latencia de ms, funciona sin red, el texto no sale del teléfono | Tamaño de descarga [#6, #11] y una flota de versiones que operar |
| **Cascada por confianza** (ADR-001) | Calidad del modelo grande solo en lo dudoso: ≤ 15% del tráfico | El p95 de las derivadas sube a ~800 ms; el umbral hay que fijarlo y vigilarlo |
| **Modelo compacto: destilado + INT8 + ONNX Runtime** (ADR-002) | Cabe en 30 MB y en 36 ms | Puntos de accuracy y un pipeline de exportación que hay que verificar |
| **Timeout + fallback** | La nube nunca bloquea al cliente más de 1.5 s | En el fallback se decide con el modelo local, peor |
| **Rollout por etapas + kill switch** por manifiesto | Una versión nueva nunca llega a todos de golpe y se retira sin publicar app | Convivir con varias versiones; la API de la nube debe aceptarlas todas |

## 2.4 Modos de falla

| Falla | Cómo se detecta | Qué hace el sistema |
|---|---|---|
| **Sin red** y la consulta es dudosa | La app sabe que está sin conexión | Respuesta provisional con el top 3 local; las acciones de cuenta piden conexión |
| **La nube no responde** o está lenta | Tiempo límite de 1.5 s; circuit breaker tras 5 fallas seguidas | Muestra la sugerencia local; el breaker deja de llamar 60 s para no saturarla |
| **El modelo es lento en un tipo de teléfono** | p95 por versión × tipo de teléfono > 50 ms durante 24 h | El manifiesto pasa ese tipo de teléfono a "solo nube" mientras se investiga |
| **Versión nueva mala** (calidad, crashes, tokenizer distinto) | Gate del rollout: % a la nube, confianza, crashes | Se detiene el rollout; el manifiesto vuelve a la versión estable [#12] |
| **Archivo de modelo corrupto** | sha256 del manifiesto ≠ el del archivo | Se descarta y sigue la versión anterior en caché |

## 2.5 Qué se mide en producción

* **Latencia:** p50/p95 de tokenizer + modelo por versión y tipo de teléfono [#1]; p95 y timeouts de la ruta a la nube [#2].
* **Tráfico y costo:** % de consultas derivadas a la nube [#9] (la primera señal de que el modelo duda más); QPS en la nube y utilización de las réplicas [#3, #5]; GB servidos por el CDN por versión [#6].
* **Memoria:** memoria de la sesión por tipo de teléfono y cierres de la app por falta de memoria [#7].
* **Calidad:** proxy de error = el cliente corrige la intención o abandona el flujo en 30 s; recall por intención en un set dorado con cada versión [#8, #8b].
* **Flota:** % de teléfonos activos en cada versión por hora; tiempo de propagación de un rollback [#12].
* La telemetría lleva contadores e histogramas, nunca el texto del cliente.

## 2.6 Supuestos

S1-S11 en la hoja de presupuestos (1.3), cada uno con cómo se verifica. Los que más pesan en este diseño: el teléfono es ~3× más lento que Colab (S3), la red móvil tiene un p95 de ~400 ms (S4) y la nube acierta ~75% en las consultas difíciles (S8). Los tres se miden en el proyecto.

<div class="salto"></div>

## 2.7 Diagrama de componentes

```mermaid
flowchart TB
  subgraph T["Teléfono · Android gama baja, 3 GB"]
    UI["Buscador de ayuda"] --> TK["Tokenizer WordPiece<br/>(misma definición que en entrenamiento)"]
    TK --> RT["Runtime: ONNX Runtime<br/>modelo INT8 ≤ 30 MB"]
    RT --> DEC{"¿confianza ≥ umbral?"}
    DEC -- sí --> FLUJO["Abrir el flujo de la intención"]
    DEC -- "no, sin red" --> PROV["Respuesta provisional<br/>(top 3 local)"]
    MAN["Agente de flota<br/>manifiesto · sha256 · kill switch"] -. carga la versión .-> RT
    TEL["Telemetría agregada<br/>(sin textos)"]
    DEC -.-> TEL
  end
  subgraph C["Nube"]
    GW["API gateway + autenticación<br/>tiempo límite 1.5 s"] --> SVC["Servicio de clasificación<br/>DistilBERT · 2 réplicas"]
    REG["Registro de modelos<br/>versión · hash · métricas"] --> CDN["CDN<br/>modelos versionados + manifiesto"]
    OBS["Tableros y alertas<br/>por versión y tipo de teléfono"]
  end
  DEC -- "no, con red" --> GW
  SVC --> FLUJO
  CDN -. descarga por Wi-Fi .-> MAN
  TEL -. lote diario .-> OBS
```

<div class="salto"></div>

## ADR-001: Cascada por confianza: el teléfono responde y la nube resuelve lo dudoso

**Contexto y fuerzas:** están en tensión la **latencia** (p95 ≤ 50 ms en el teléfono [#1], cuando solo la red móvil ya cuesta ~400 ms en p95, S4), el **funcionamiento sin conexión** [#10], el **tamaño** (≤ 30 MB [#11]: DistilBERT pesa ~67 MB aun en INT8) y la **calidad** (≥ 90% [#8]). Lo que cabe en el teléfono probablemente no llega solo al 90%, y lo que llega al 90% no cabe en el teléfono ni responde a tiempo por la red. El **tráfico a la nube** está limitado a 15% [#9].

**Decisión:** patrón de **cascada por confianza**. El modelo del teléfono clasifica todas las consultas; si su probabilidad máxima es ≥ un umbral *u*, responde él; si no, la consulta va al DistilBERT de la nube (tiempo límite 1.5 s). Sin red, la consulta dudosa recibe una respuesta provisional con el top 3 local. Así el 85% o más de las consultas se resuelve en ms y sin red, y la calidad del modelo grande se paga solo en lo difícil. La regla para fijar *u* se escribe antes de medir: en una validación separada del train (10%, estratificada, semilla 77), se elige el umbral más bajo con accuracy local ≥ 93% [#8a]; luego se verifica en el test que el sistema dé ≥ 90% con ≤ 15% a la nube. Si no cumple, no se mueve el umbral: se cambia el modelo local (ADR-002). El umbral viaja en el manifiesto de la flota, así que se ajusta sin publicar la app.

**Alternativas descartadas:**
* **Todo en la nube:** rompe la latencia (≥ 400 ms contra 50 ms) y no funciona sin conexión. Es barata (~292 USD al mes [#5]), pero el costo no es el presupuesto que manda aquí.
* **Todo en el teléfono, sin nube:** con ≤ 30 MB se espera ~89-90%, en el límite del requisito, y sin forma de rescatar las consultas difíciles. Cada mejora exigiría otra descarga para toda la flota (~1,200-3,060 USD [#6]).
* **Umbral elegido a ojo o en el test:** el umbral mueve a la vez calidad, costo y latencia; fijarlo en el test haría que el número reportado deje de ser honesto.

**Consecuencias:**
* **Empeora el p95 de las consultas derivadas** (≤ 15%): pasa a ~500-800 ms. La cascada mejora el promedio, no el p95 de todas. Se mide con E[lat] = L_local + (1 − f) · L_nube y con el p95 de la ruta a la nube por separado [#2].
* **Hay dos modelos que mantener**, y la nube debe aceptar consultas de teléfonos con versiones locales viejas.
* **El % derivado a la nube se vuelve la señal de alerta:** si sube de 15%, el modelo local duda más (consultas nuevas, una versión mala). Se vigila en la telemetría por versión.
* **Se mide en el proyecto** la tabla de umbrales: % a la nube, accuracy local, accuracy de la nube en las derivadas (comprueba S8) y accuracy del sistema.

<div class="salto"></div>

## ADR-002: En el teléfono, un modelo de 4 capas destilado de DistilBERT, en INT8 y con ONNX Runtime

**Contexto y fuerzas:** el **tamaño** (≤ 30 MB [#11], y cada MB cuesta ~100 USD por versión distribuida [#6]) choca con la **calidad local** (≥ 93% en lo que el teléfono responde solo [#8a]). Se suman la **latencia** (tokenizer + modelo ≤ 39 ms en el teléfono, ≤ 13 ms en Colab [#1a, #1b]), la **memoria** (≤ 150 MB [#7]) y la **portabilidad**: el mismo modelo debe correr en Android, iOS y el navegador, procesando la entrada igual que en Python. Por órdenes de magnitud (bytes por parámetro): DistilBERT tiene 67.0M parámetros → 268 MB en FP32 y ~67 MB en INT8, así que no cabe. Un BERT de 4 capas × 256 (11.2M) en INT8 pesa ~12 MB; uno de 4 × 512 (28.8M) pesa ~29 MB, sin margen.

**Decisión:** tres técnicas en cadena.
1. **Destilar** DistilBERT (el profesor) en un BERT de **4 capas × 256**, con la pérdida 0.5 · CE + 0.5 · T² · KL y T = 2, eligiendo la mejor época en la validación. El estudiante comparte el vocabulario de DistilBERT, así que el mismo tokenizer sirve en todos lados.
2. **Cuantizar a INT8** con cuantización dinámica post-entrenamiento: el primer paso del orden práctico de la clase 4, sin datos de calibración.
3. **Ejecutar con ONNX Runtime**, que corre el mismo `.onnx` en Android, iOS y el navegador, con el tokenizer portado y una prueba de paridad de ids contra Python que debe dar 100%.

Si en cascada no se cumple ≥ 90% de sistema con ≤ 15% a la nube, se sube al 4 × 512. Esta regla se fija hoy, antes de medir.

**Alternativas descartadas:**
* **DistilBERT en INT8 (~67 MB) o INT4 (~35 MB):** no caben. Además, sin kernels INT4 en la CPU del teléfono, el INT4 se descomprime para calcular y es más lento. Se mide como punto de referencia.
* **Poda no estructurada:** las matrices siguen densas, así que el modelo no baja ni de tamaño ni de latencia en el runtime. Se mide como control.
* **TF-IDF + regresión logística:** responde en menos de 1 ms, pero se espera ~87% y poca confianza en las paráfrasis, así que mandaría más de 15% a la nube. Se mide como referencia.
* **LiteRT, Core ML o ExecuTorch:** sirven en el teléfono, pero exigen una cadena de conversión por plataforma y no corren en el navegador.

**Consecuencias:**
* **Empeora la calidad local** frente a DistilBERT (predicción: −3 a −4 puntos), y la cascada lo compensa (ADR-001). Se mide la frontera de Pareto completa: línea base, ONNX FP32 e INT8, los estudiantes, los controles y TF-IDF.
* **Aparece un pipeline nuevo** (destilar → exportar → cuantizar → empaquetar con sha256) con dos puntos donde la salida puede cambiar sin dar error: la exportación y el tokenizer en otro lenguaje. Se mide con pruebas de paridad: ids iguales al 100% y ONNX FP32 contra PyTorch ≥ 99.9% de predicciones iguales.
* **Cada versión nueva cuesta reentrenar**: minutos por estudiante con una GPU T4.
* **El 70% del estudiante son embeddings.** Si el tamaño se aprieta, la siguiente palanca es recortar el vocabulario, no quitar más capas.

<div class="salto"></div>

<div class="normal"></div>

# Anexo D · Tarea 2 · Medir el "antes"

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