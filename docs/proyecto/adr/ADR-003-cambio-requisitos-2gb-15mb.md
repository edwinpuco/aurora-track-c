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
