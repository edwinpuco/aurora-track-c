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
