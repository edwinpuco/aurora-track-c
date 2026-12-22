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
