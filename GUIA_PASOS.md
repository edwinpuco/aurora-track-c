# Guía paso a paso: correr en Colab, corregir los documentos y entregar

## Fase 1 · Tarea 2 en Colab (≈ 20 min)

1. Entra a <https://colab.research.google.com> → *Archivo → Subir notebook* → `notebooks/C1_tarea2_linea_base.ipynb`.
2. *Entorno de ejecución → Cambiar tipo de entorno → CPU* → Guardar.
3. *Entorno de ejecución → Ejecutar todo*. No toques el notebook mientras mide (la celda de la línea base tarda unos 3 minutos).
4. Revisa la salida de la celda "Variación entre corridas": si dice **⚠ Dispersión > 15%**, vuelve a correr la celda de la línea base y anótalo.
5. La última celda descarga 5 archivos. Guárdalos en una carpeta `resultados/tarea2/` del proyecto:
   `resultados_track_c.csv`, `predicciones_track_c.json`, `pareto_track_c.png`, `desglose_latencia_tarea2.json`, `contra_tarea1.csv`.
6. *Archivo → Descargar → Descargar .ipynb* → guárdalo como `resultados/tarea2/C1_tarea2_linea_base_ejecutado.ipynb` (debe tener las salidas visibles).

## Fase 2 · Proyecto en Colab (≈ 15 min con GPU + 30 min con CPU)

**Parte A · con GPU (destilar y exportar)**
1. Sube `notebooks/C2_proyecto_track_c.ipynb`.
2. *Cambiar tipo de entorno → GPU T4*.
3. Corre las celdas de la **parte 0** y la **parte 1**, en orden. Colab pedirá permiso para usar Google Drive: acéptalo. Todo queda en `MyDrive/aurora_track_c/`.
4. Revisa la celda 1.6 (paridad): `tokenizer_ids_identicos` debe ser **1.0**. Si un `assert` falla, detente y revisa (o pásame el error).
5. Sube tu `predicciones_track_c.json` (de la tarea 2) a `MyDrive/aurora_track_c/`, desde Google Drive en el navegador.

**Parte B · con CPU (medir)**
6. *Cambiar tipo de entorno → CPU* (se reinicia la sesión; los archivos siguen en Drive).
7. Corre otra vez la **parte 0** y luego las **partes 2 a 6**. La parte 2 mide 10 variantes, cada una en un proceso nuevo (~20 min).
8. Si alguna variante sale en la tabla de "dispersión > 15%": pon `REMEDIR = True`, vuelve a correr solo `medir("<variante>")` y anótalo.
9. Al final se descargan `entrega_proyecto_track_c.zip` y `web_export.zip`. Descomprime el primero en `resultados/proyecto/`.
10. Descarga también el notebook ejecutado: `resultados/proyecto/C2_proyecto_track_c_ejecutado.ipynb`.

> Si te quedas sin GPU, la parte 1 también corre en CPU: ~1.5 h, sin cambiar nada.

## Fase 3 · Probar la app en el navegador y en un teléfono

1. Descomprime `web_export.zip` **dentro de** `web/` (quedan `web/manifest.json`, `web/bench.json` y `web/modelos/1.0.0/`).
2. En PowerShell, desde la carpeta `aurora-track-c`:
   `powershell -ExecutionPolicy Bypass -File web\descargar_vendor.ps1` y luego `powershell -ExecutionPolicy Bypass -File web\servir.ps1`
3. Abre <http://localhost:8080>, escribe una consulta en inglés (p. ej. *my card hasn't arrived yet*) y pulsa **Medir**. La paridad de ids debe dar 100%.
4. **En el teléfono** (hace falta https): sube el repositorio a GitHub (Fase 5) y activa *Settings → Pages → Branch: main, carpeta /root*. Abre `https://<usuario>.github.io/<repo>/web/` en un Android de gama baja, pulsa **Medir** y **Descargar resultados (JSON)**. Ese JSON trae el factor k medido y el p95 en el teléfono.
5. Para probar el modo sin conexión: abre la página una vez, activa el modo avión y recarga.

## Fase 4 · Corregir los documentos con los números

Regla: **se completa con el número y, si el número contradice el texto, se corrige el texto**. Los objetivos de la tarea 1 no se tocan.

| Documento | De dónde salen los ⟦…⟧ |
|---|---|
| `docs/tarea2/analisis_tarea2.md` | `contra_tarea1.csv`, `desglose_latencia_tarea2.json`, `resultados_track_c.csv` y la celda "Condiciones" del notebook C1 |
| `docs/proyecto/design_doc_final.md` | `resumen_resultados.md` (todas las tablas), `cascada_umbrales_test.csv`, `predicciones_vs_medido.csv` y el JSON del teléfono |
| `docs/proyecto/adr/ADR-003-*.md` | `contra_presupuestos.csv`, `cascadas_resumen.csv` |
| `docs/proyecto/plan_flota.md` | el tamaño final del paquete (sección 5) |
| `docs/tarea1/hoja_presupuestos.csv` | columnas `valor_medido` y `cumple` (para el proyecto) |

Checklist de corrección:
- [ ] Ningún ⟦ ⟧ sin llenar: búscalo con *Ctrl+Shift+F* en VS Code.
- [ ] Cada frase marcada con ✎ revisada contra su número; luego borra el ✎.
- [ ] Borrar los recuadros "Para completar" / "Cómo completar esta página".
- [ ] Citar con fecha y enlace el precio de la réplica en la nube (supuesto S5) y del CDN (S6). Si cambian, recalcula las filas #5 y #6.
- [ ] Llenar la sección 6 "Lo que no funcionó" con todo lo que realmente intentaste, incluido cualquier error o repetición.
- [ ] Si el estudiante 4×256 **no** cumple (accuracy del sistema < 90% o > 15% a la nube), no ajustes el umbral a mano: aplica la regla de ADR-003 y documéntalo. Puedes pedirme ayuda con eso.
- [ ] Revisar la extensión: design doc de la tarea 1 ≤ 2 páginas + diagrama; design doc final ≤ 4 páginas.

**Convertir a PDF (si lo piden en PDF):** en VS Code instala la extensión *Markdown PDF* → clic derecho en el .md → *Markdown PDF: Export (pdf)*. Para el diagrama Mermaid: pégalo en <https://mermaid.live>, exporta PNG y reemplaza el bloque por la imagen.

## Fase 5 · Qué subir en cada entrega

Todo se entrega **7 días después de la clase 3** (la tarea 1 y la 2 van como anexos del proyecto). Si el aula virtual tiene un buzón por tarea, sube así:

| Entrega | Archivos |
|---|---|
| **Tarea 1 (20%)** | `docs/tarea1/01_hoja_presupuestos.md` (+ `hoja_presupuestos.csv`), `docs/tarea1/02_design_doc.md`, `docs/tarea1/adr/ADR-001-*.md`, `ADR-002-*.md` (en PDF o Markdown) |
| **Tarea 2 (20%)** | `C1_tarea2_linea_base_ejecutado.ipynb`, `resultados_track_c.csv`, `predicciones_track_c.json`, `pareto_track_c.png`, `desglose_latencia_tarea2.json`, `contra_tarea1.csv` y `docs/tarea2/analisis_tarea2.md` (una página) |
| **Proyecto (60%)** | Enlace al **repositorio de GitHub** con todo `aurora-track-c/` (código, README, notebooks ejecutados, `resultados/`, `web/` con el modelo) + `docs/proyecto/design_doc_final.md` (≤ 4 páginas, anexos: tarea 1 y tarea 2), `ADR-003`, `plan_flota.md` |

**Subir el repositorio a GitHub** (desde la carpeta `aurora-track-c`):
```
git init
git add .
git commit -m "Proyecto track C: clasificador de intenciones de Aurora en el borde"
git branch -M main
git remote add origin https://github.com/<usuario>/aurora-track-c.git
git push -u origin main
```
(Antes, crea el repositorio vacío en github.com. No subas `harness_c.py`: los notebooks lo descargan del repo oficial.)
