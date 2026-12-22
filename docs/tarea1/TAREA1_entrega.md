# Tarea 1 · Diseño del sistema · Track C: el clasificador de intenciones en la app

**Curso:** Optimizar y escalar sistemas de IA (edge y cloud) · **Profesor:** Carlos Ochoa  
**Estudiante:** Edwin Santiago Puco Zapata  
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
