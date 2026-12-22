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

<!-- salto -->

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
