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
