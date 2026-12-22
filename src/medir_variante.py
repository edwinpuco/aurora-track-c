"""
medir_variante.py · Mide UNA variante con el harness oficial, en un proceso nuevo.

Por qué un proceso por variante: la guía del curso dice que, para comparar memoria,
hay que reiniciar el entorno antes de cada variante. Lanzar cada medición como
subproceso da el mismo efecto (proceso limpio, RSS propio) sin reiniciar Colab a mano.
El harness no se toca: se llama H.configurar() y H.medir(...) tal cual.

Uso (desde la carpeta de trabajo, donde están harness_c.py y aurora_c.py):
    python medir_variante.py --variante mini_int8 --artefactos artefactos
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.getcwd())
import harness_c as H  # noqa: E402
import aurora_c as A   # noqa: E402

SHA_OFICIAL = "25b868f8154c"


def construir(variante: str, art: str, umbral: float | None):
    """Devuelve (predecir, nombre, ruta_modelo, notas_extra)."""
    P = lambda *p: os.path.join(art, *p)  # noqa: E731
    if variante == "base_pt":
        return H.predictor_hf("linea_base_distilbert"), "Línea base · PyTorch FP32", "linea_base_distilbert", ""
    if variante == "poda50_pt":
        return (H.predictor_hf(P("hf", "distilbert_poda50")), "DistilBERT · poda 50% no estructurada",
                P("hf", "distilbert_poda50"), "sin reentrenar")
    if variante == "capas4_pt":
        return (H.predictor_hf(P("hf", "distilbert_4capas")), "DistilBERT · 4 de 6 capas",
                P("hf", "distilbert_4capas"), "sin reentrenar")
    paquetes = {
        "base_onnx_fp32": ("distilbert_fp32", "DistilBERT · ONNX FP32"),
        "base_onnx_int8": ("distilbert_int8", "DistilBERT · ONNX INT8 dinámico"),
        "small_int8": ("small_int8", "Estudiante L4-H512 · destilado + ONNX INT8"),
        "mini_fp32": ("mini_fp32", "Estudiante L4-H256 · destilado + ONNX FP32"),
        "mini_int8": ("mini_int8", "Estudiante L4-H256 · destilado + ONNX INT8"),
        "tiny_int8": ("tiny_int8", "Estudiante L2-H128 · destilado + ONNX INT8"),
    }
    if variante in paquetes:
        carpeta, nombre = paquetes[variante]
        return A.PredictorONNX(P("paquetes", carpeta), hilos=H.HILOS), nombre, P("paquetes", carpeta), \
            "paquete = model.onnx + tokenizer.json"
    if variante == "cascada":
        if umbral is None:
            with open(P("umbral.json"), encoding="utf-8") as f:
                umbral = json.load(f)["umbral"]
        local = A.PredictorONNX(P("paquetes", "mini_int8"), hilos=H.HILOS)
        nube = A.PredictorONNX(P("paquetes", "distilbert_fp32"), hilos=H.HILOS)
        pred = A.PredictorCascada(local, nube, umbral)
        return (pred, f"Cascada L4-H256 INT8 -> DistilBERT (u={umbral:.2f})", P("paquetes", "mini_int8"),
                "latencia SIN red: la nube corre en el mismo proceso; tamaño = solo lo que va al teléfono")
    if variante == "tfidf":
        import pickle
        with open(P("tfidf.pkl"), "rb") as f:
            modelo = pickle.load(f)
        return (lambda t: modelo.predict(t).tolist()), "TF-IDF + LogReg (referencia)", P("tfidf.pkl"), ""
    raise SystemExit(f"Variante desconocida: {variante}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variante", required=True)
    ap.add_argument("--artefactos", default="artefactos")
    ap.add_argument("--umbral", type=float, default=None)
    ap.add_argument("--notas", default="")
    a = ap.parse_args()

    H.configurar()
    if H._sha_harness() != SHA_OFICIAL:
        raise SystemExit(f"harness_c.py no es el oficial ({H._sha_harness()} != {SHA_OFICIAL})")
    datos = H.cargar_banking77()
    rss_antes = A.rss_mb()
    t0 = time.perf_counter()
    predecir, nombre, ruta, notas = construir(a.variante, a.artefactos, a.umbral)
    carga_s = time.perf_counter() - t0
    rss_cargado = A.rss_mb()
    notas = " · ".join(x for x in (notas, a.notas) if x)
    fila = H.medir(predecir, nombre=nombre, ruta_modelo=ruta, datos=datos, notas=notas)

    # Memoria incremental del modelo (lo que pesaría en el teléfono), aparte del CSV oficial.
    extra = {"fecha": fila["fecha"], "variante": a.variante, "nombre": nombre,
             "rss_antes_mb": round(rss_antes or 0), "rss_modelo_cargado_mb": round(rss_cargado or 0),
             "rss_final_mb": fila["rss_mb"],
             "incremento_carga_mb": round((rss_cargado or 0) - (rss_antes or 0), 1),
             "incremento_total_mb": round(float(fila["rss_mb"] or 0) - (rss_antes or 0), 1),
             "segundos_carga": round(carga_s, 2), "harness_sha": H._sha_harness(),
             # en la cascada: fracción de llamadas que fueron a la nube durante toda la medición
             "pct_nube_en_medicion": (round(predecir.n_nube / max(1, predecir.n_total), 4)
                                      if isinstance(predecir, A.PredictorCascada) else "")}
    nuevo = not os.path.exists("memoria_track_c.csv")
    with open("memoria_track_c.csv", "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(extra))
        if nuevo:
            w.writeheader()
        w.writerow(extra)
    print("memoria:", extra)


if __name__ == "__main__":
    main()
