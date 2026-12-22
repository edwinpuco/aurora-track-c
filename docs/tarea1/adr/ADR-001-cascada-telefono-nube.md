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
