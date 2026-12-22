"""
aurora_c.py · Utilidades del proyecto Track C (clasificador de intenciones de Aurora).

Este módulo NO reemplaza ni modifica harness_c.py: solo construye funciones `predecir`
(lista de textos -> lista de índices 0..76) y artefactos que luego se miden con
H.medir(...), exactamente como pide la guía del curso.

Contenido
  * Tokenizer ligero (librería `tokenizers`, sin torch), igual al de la línea base.
  * PredictorONNX y PredictorCascada (teléfono -> nube por confianza).
  * Destilación profesor -> estudiante (Hinton et al.; S4).
  * Variantes "de control": poda no estructurada y quitar capas sin reentrenar.
  * Exportación a ONNX, cuantización dinámica INT8 y empaquetado (modelo + tokenizer).
  * Tabla de umbrales de la cascada.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import time

import numpy as np

SEED = 77
MAX_LENGTH = 64          # el mismo que usa harness_c (H.MAX_LENGTH)
NUM_CLASES = 77

# Estudiantes candidatos (Turc et al., 2019, "Well-Read Students Learn Better").
# Comparten el vocabulario uncased de 30,522 tokens con DistilBERT, así que usan
# el MISMO tokenizer que la línea base: una sola definición de la entrada.
ESTUDIANTES = {
    "small": "google/bert_uncased_L-4_H-512_A-8",   # ~28.8M parámetros
    "mini": "google/bert_uncased_L-4_H-256_A-4",    # ~11.2M parámetros
    "tiny": "google/bert_uncased_L-2_H-128_A-2",    # ~4.4M parámetros
}


# ---------------------------------------------------------------- utilidades
def rss_mb() -> float | None:
    try:
        import psutil
        return psutil.Process().memory_info().rss / 1e6
    except ImportError:
        return None


def sha256_archivo(ruta: str) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def tamano_mb(ruta: str) -> float:
    if os.path.isfile(ruta):
        return os.path.getsize(ruta) / 1e6
    return sum(os.path.getsize(os.path.join(r, a)) for r, _, fs in os.walk(ruta) for a in fs) / 1e6


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def fijar_semillas(semilla: int = SEED) -> None:
    random.seed(semilla)
    np.random.seed(semilla)
    try:
        import torch
        torch.manual_seed(semilla)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(semilla)
    except ImportError:
        pass


def particion_validacion(etiquetas: list[int], fraccion: float = 0.10, semilla: int = SEED):
    """Separa una validación estratificada del train de Banking77.

    El test (3,080) queda intacto para el harness. La validación sirve para elegir
    el mejor epoch del estudiante y el umbral de la cascada sin mirar el test.
    """
    rng = random.Random(semilla)
    por_clase: dict[int, list[int]] = {}
    for i, y in enumerate(etiquetas):
        por_clase.setdefault(y, []).append(i)
    val = []
    for y, idx in sorted(por_clase.items()):
        rng.shuffle(idx)
        val.extend(idx[:max(1, round(len(idx) * fraccion))])
    val = sorted(val)
    val_set = set(val)
    entrenamiento = [i for i in range(len(etiquetas)) if i not in val_set]
    return entrenamiento, val


# ---------------------------------------------------------------- tokenizer
def cargar_tokenizer(ruta_tokenizer_json: str, max_length: int = MAX_LENGTH):
    """Tokenizer rápido de Hugging Face leído directo de tokenizer.json.

    Es la misma definición que usa la línea base (AutoTokenizer), pero sin cargar
    transformers ni torch: es lo que correría en un servicio liviano o, portado a
    JavaScript/Kotlin, en el teléfono.
    """
    import tokenizers as tk
    tok = tk.Tokenizer.from_file(ruta_tokenizer_json)
    if hasattr(tok, "enable_truncation"):            # tokenizers < 1.0
        tok.enable_truncation(max_length=max_length)
        tok.enable_padding(pad_id=0, pad_token="[PAD]")
    else:                                             # tokenizers >= 1.0: opciones + compile()
        tok.truncation = tk.Truncation(max_length=max_length)
        tok.padding = tk.Padding(pad_id=0, pad_token="[PAD]")
        tok = tok.compile()
    assert tok.token_to_id("[PAD]") == 0, "Se esperaba [PAD] = 0 (vocabulario BERT uncased)"
    return tok


def ids_de(tok, texto: str) -> list[int]:
    """ids de un solo texto (sin padding), con [CLS] y [SEP]."""
    return [int(x) for x in tok.encode(texto).ids]


def codificar(tok, textos: list[str]):
    encs = tok.encode_batch(list(textos))
    ids = np.array([list(e.ids) for e in encs], dtype=np.int64)
    mascara = np.array([list(e.attention_mask) for e in encs], dtype=np.int64)
    return ids, mascara


# ---------------------------------------------------------------- predictores
class PredictorONNX:
    """predecir(textos) -> índices, con ONNX Runtime en CPU y el tokenizer ligero."""

    def __init__(self, carpeta_paquete: str, hilos: int = 2, archivo_modelo: str = "model.onnx"):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = hilos
        so.inter_op_num_threads = 1
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.ruta = carpeta_paquete
        self.sesion = ort.InferenceSession(os.path.join(carpeta_paquete, archivo_modelo), so,
                                           providers=["CPUExecutionProvider"])
        self.entradas = {i.name for i in self.sesion.get_inputs()}
        self.tok = cargar_tokenizer(os.path.join(carpeta_paquete, "tokenizer.json"))

    def logits(self, textos):
        ids, mascara = codificar(self.tok, textos)
        feed = {"input_ids": ids, "attention_mask": mascara}
        if "token_type_ids" in self.entradas:
            feed["token_type_ids"] = np.zeros_like(ids)
        return self.sesion.run(None, feed)[0]

    def proba(self, textos):
        return softmax(self.logits(textos))

    def __call__(self, textos):
        return self.logits(textos).argmax(-1).tolist()


class PredictorCascada:
    """Cascada por confianza (S2 familia 4 y S5): el modelo local responde si su
    probabilidad máxima es >= umbral; si no, la consulta va al modelo de la nube.

    En Colab la "nube" corre en el mismo proceso, así que la latencia que mide el
    harness NO incluye la red: se reporta aparte con E[lat] = Le + (1 - f) * Lc.
    """

    def __init__(self, local, nube, umbral: float):
        self.local, self.nube, self.umbral = local, nube, float(umbral)
        self.n_total = 0
        self.n_nube = 0

    def __call__(self, textos):
        textos = list(textos)
        p = self.local.proba(textos)
        pred = p.argmax(-1)
        bajos = np.where(p.max(-1) < self.umbral)[0]
        if len(bajos):
            pred[bajos] = self.nube([textos[i] for i in bajos])
        self.n_total += len(textos)
        self.n_nube += len(bajos)
        return [int(x) for x in pred]


# ---------------------------------------------------------------- torch: profesor y estudiantes
def _dispositivo():
    import torch
    return "cuda" if torch.cuda.is_available() else "cpu"


def logits_hf(carpeta_modelo: str, textos: list[str], batch: int = 64, tokenizer=None) -> np.ndarray:
    """Logits de un modelo guardado con save_pretrained (el profesor, por ejemplo)."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = tokenizer or AutoTokenizer.from_pretrained(carpeta_modelo)
    dev = _dispositivo()
    modelo = AutoModelForSequenceClassification.from_pretrained(carpeta_modelo).eval().to(dev)
    salida = []
    with torch.inference_mode():
        for i in range(0, len(textos), batch):
            enc = tok(textos[i:i + batch], padding=True, truncation=True, max_length=MAX_LENGTH,
                      return_tensors="pt")
            salida.append(modelo(input_ids=enc["input_ids"].to(dev),
                                 attention_mask=enc["attention_mask"].to(dev)).logits.float().cpu().numpy())
    return np.concatenate(salida)


def cargar_estudiante(base: str, clases: list[str]):
    """Carga un BERT preentrenado con una cabeza nueva de len(clases) salidas.

    Los repos google/bert_uncased_L-4_H-256/512 solo traen pytorch_model.bin en el
    formato antiguo (anterior a PyTorch 1.6), que torch >= 2.6 no carga con
    weights_only=True. Si la carga normal falla, se baja el checkpoint oficial de
    Google (fuente confiable), se carga con weights_only=False y se verifica que lo
    único sin cargar sea la cabeza de clasificación nueva.
    """
    import torch
    from transformers import AutoConfig, AutoModelForSequenceClassification
    kw = dict(num_labels=len(clases), id2label=dict(enumerate(clases)),
              label2id={c: i for i, c in enumerate(clases)})
    try:
        return AutoModelForSequenceClassification.from_pretrained(base, **kw)
    except Exception as e:  # noqa: BLE001
        print(f"  carga estándar falló ({type(e).__name__}); uso el checkpoint legado de {base}")
    from huggingface_hub import hf_hub_download
    modelo = AutoModelForSequenceClassification.from_config(AutoConfig.from_pretrained(base, **kw))
    sd = torch.load(hf_hub_download(base, "pytorch_model.bin"), map_location="cpu", weights_only=False)
    sd = {k.replace("LayerNorm.gamma", "LayerNorm.weight").replace("LayerNorm.beta", "LayerNorm.bias"): v
          for k, v in sd.items()}
    faltan, sobran = modelo.load_state_dict(sd, strict=False)
    faltan = [k for k in faltan if not k.startswith("classifier.") and "position_ids" not in k]
    if faltan:
        raise RuntimeError(f"Pesos sin cargar en {base}: {faltan[:5]}")
    print(f"  {base}: pesos preentrenados cargados (ignorados {len(sobran)} de la cabeza de preentrenamiento)")
    return modelo


def destilar(base: str, salida: str, tokenizer, clases: list[str],
             textos: list[str], etiquetas: list[int], logits_profesor: np.ndarray,
             textos_val: list[str], etiquetas_val: list[int],
             epocas: int = 15, lr: float = 1e-4, batch: int = 32, temperatura: float = 2.0,
             alfa: float = 0.5, paciencia: int = 4, semilla: int = SEED) -> dict:
    """Entrena un estudiante con L = a*CE(y, p_s) + (1-a)*T^2*KL(p_t^T || p_s^T)  (S4).

    Guarda el mejor epoch según la accuracy de validación (no mira el test).
    """
    import copy
    import torch
    import torch.nn.functional as F
    from transformers import AutoModelForSequenceClassification

    fijar_semillas(semilla)
    dev = _dispositivo()
    modelo = cargar_estudiante(base, clases)
    if modelo.config.vocab_size != len(tokenizer):
        raise ValueError(f"El vocabulario del estudiante ({modelo.config.vocab_size}) no coincide "
                         f"con el tokenizer de la línea base ({len(tokenizer)}).")
    modelo.to(dev)
    opt = torch.optim.AdamW(modelo.parameters(), lr=lr, weight_decay=0.01)
    pasos_ep = (len(textos) + batch - 1) // batch
    total, calentar = epocas * pasos_ep, max(1, int(0.06 * epocas * pasos_ep))
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: (s + 1) / calentar if s < calentar else max(0.0, (total - s) / (total - calentar)))
    lt_todo = torch.tensor(logits_profesor, dtype=torch.float32)
    y_todo = torch.tensor(etiquetas, dtype=torch.long)
    rng = random.Random(semilla)

    def acc_val():
        modelo.eval()
        aciertos = 0
        with torch.inference_mode():
            for i in range(0, len(textos_val), 128):
                enc = tokenizer(textos_val[i:i + 128], padding=True, truncation=True,
                                max_length=MAX_LENGTH, return_tensors="pt")
                p = modelo(input_ids=enc["input_ids"].to(dev),
                           attention_mask=enc["attention_mask"].to(dev)).logits.argmax(-1).cpu()
                aciertos += int((p == torch.tensor(etiquetas_val[i:i + 128])).sum())
        return aciertos / len(textos_val)

    historia, mejor, mejor_estado, sin_mejora, t0 = [], -1.0, None, 0, time.time()
    for ep in range(epocas):
        modelo.train()
        orden = list(range(len(textos)))
        rng.shuffle(orden)
        perdida = 0.0
        for i in range(0, len(orden), batch):
            idx = orden[i:i + batch]
            enc = tokenizer([textos[j] for j in idx], padding=True, truncation=True,
                            max_length=MAX_LENGTH, return_tensors="pt")
            logits = modelo(input_ids=enc["input_ids"].to(dev),
                            attention_mask=enc["attention_mask"].to(dev)).logits
            y, lt = y_todo[idx].to(dev), lt_todo[idx].to(dev)
            ce = F.cross_entropy(logits, y)
            kl = F.kl_div(F.log_softmax(logits / temperatura, -1), F.softmax(lt / temperatura, -1),
                          reduction="batchmean") * temperatura ** 2
            loss = alfa * ce + (1 - alfa) * kl
            loss.backward()
            torch.nn.utils.clip_grad_norm_(modelo.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            perdida += loss.item() * len(idx)
        a = acc_val()
        historia.append({"epoca": ep + 1, "perdida": perdida / len(orden), "acc_val": a})
        print(f"  época {ep + 1:>2}/{epocas} · pérdida {perdida / len(orden):.4f} · acc val {a:.4f}")
        if a > mejor:
            mejor, mejor_estado, sin_mejora = a, copy.deepcopy(modelo.state_dict()), 0
        else:
            sin_mejora += 1
            if sin_mejora >= paciencia:
                print("  parada temprana")
                break
    modelo.load_state_dict(mejor_estado)
    modelo.eval().to("cpu")
    modelo.save_pretrained(salida)
    tokenizer.save_pretrained(salida)
    info = {"base": base, "acc_val": mejor, "epocas_corridas": len(historia),
            "segundos": round(time.time() - t0, 1), "dispositivo": dev,
            "parametros": sum(p.numel() for p in modelo.parameters()), "historia": historia,
            "hiper": {"lr": lr, "batch": batch, "T": temperatura, "alfa": alfa, "epocas": epocas}}
    with open(os.path.join(salida, "destilacion.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    print(f"  guardado en {salida} · acc val {mejor:.4f} · {info['parametros'] / 1e6:.1f}M parámetros")
    return info


def podar_no_estructurado(carpeta_in: str, carpeta_out: str, cantidad: float = 0.5) -> str:
    """Poda L1 no estructurada de las capas Linear del encoder (sin reentrenar).
    Control de S4: deja ceros sueltos en matrices densas."""
    import torch
    from torch.nn.utils import prune
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    m = AutoModelForSequenceClassification.from_pretrained(carpeta_in).eval()
    n = 0
    for nombre, mod in m.named_modules():
        if isinstance(mod, torch.nn.Linear) and ".layer." in nombre:
            prune.l1_unstructured(mod, "weight", amount=cantidad)
            prune.remove(mod, "weight")
            n += 1
    m.save_pretrained(carpeta_out)
    AutoTokenizer.from_pretrained(carpeta_in).save_pretrained(carpeta_out)
    print(f"Poda {cantidad:.0%} en {n} capas Linear -> {carpeta_out}")
    return carpeta_out


def quitar_capas(carpeta_in: str, carpeta_out: str, conservar=(0, 2, 4, 5)) -> str:
    """Deja solo algunas capas del transformer de DistilBERT, sin reentrenar (control de S4)."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    m = AutoModelForSequenceClassification.from_pretrained(carpeta_in).eval()
    capas = m.distilbert.transformer.layer
    m.distilbert.transformer.layer = torch.nn.ModuleList([capas[i] for i in conservar])
    m.config.n_layers = len(conservar)
    m.save_pretrained(carpeta_out)
    AutoTokenizer.from_pretrained(carpeta_in).save_pretrained(carpeta_out)
    print(f"Capas conservadas {list(conservar)} de {len(capas)} -> {carpeta_out}")
    return carpeta_out


# ---------------------------------------------------------------- ONNX
def exportar_onnx(carpeta_hf: str, salida_onnx: str) -> str:
    """Exporta a ONNX (opset 17, ejes dinámicos), con la atención 'eager' para un grafo simple."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(carpeta_hf)
    try:
        modelo = AutoModelForSequenceClassification.from_pretrained(carpeta_hf, attn_implementation="eager").eval()
    except (TypeError, ValueError):
        modelo = AutoModelForSequenceClassification.from_pretrained(carpeta_hf).eval()
    ej = tok(["how do I activate my card"], return_tensors="pt")
    os.makedirs(os.path.dirname(salida_onnx) or ".", exist_ok=True)
    torch.onnx.export(modelo, (ej["input_ids"], ej["attention_mask"]), salida_onnx,
                      input_names=["input_ids", "attention_mask"], output_names=["logits"],
                      dynamic_axes={"input_ids": {0: "b", 1: "s"}, "attention_mask": {0: "b", 1: "s"},
                                    "logits": {0: "b"}},
                      opset_version=17, dynamo=False)
    return salida_onnx


def cuantizar_int8(entrada_onnx: str, salida_onnx: str) -> str:
    """PTQ dinámica INT8 (pesos INT8, activaciones al vuelo). Incluye MatMul y Gather (embeddings)."""
    from onnxruntime.quantization import QuantType, quantize_dynamic
    quantize_dynamic(entrada_onnx, salida_onnx, weight_type=QuantType.QInt8)
    return salida_onnx


def empaquetar(carpeta_hf: str, destino: str, int8: bool) -> str:
    """Paquete = lo que bajaría el teléfono: model.onnx + tokenizer.json (+ manifiesto).

    El tamaño que mide el harness (ruta_modelo=destino) incluye el tokenizer, porque
    también se descarga."""
    os.makedirs(destino, exist_ok=True)
    fp32 = os.path.join(destino, "model.onnx")
    if int8:
        tmp = os.path.join(destino, "_fp32_tmp.onnx")
        exportar_onnx(carpeta_hf, tmp)
        cuantizar_int8(tmp, fp32)
        os.remove(tmp)
        datos_ext = tmp + ".data"
        if os.path.exists(datos_ext):
            os.remove(datos_ext)
    else:
        exportar_onnx(carpeta_hf, fp32)
    shutil.copy(os.path.join(carpeta_hf, "tokenizer.json"), os.path.join(destino, "tokenizer.json"))
    with open(os.path.join(carpeta_hf, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    clases = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
    manifiesto = {"origen": os.path.basename(os.path.normpath(carpeta_hf)), "int8": int8,
                  "sha256_modelo": sha256_archivo(fp32), "bytes_modelo": os.path.getsize(fp32),
                  "sha256_tokenizer": sha256_archivo(os.path.join(destino, "tokenizer.json")),
                  "max_length": MAX_LENGTH, "clases": clases}
    with open(os.path.join(destino, "paquete.json"), "w", encoding="utf-8") as f:
        json.dump(manifiesto, f, ensure_ascii=False, indent=1)
    print(f"Paquete {destino}: {tamano_mb(destino):.1f} MB (modelo {os.path.getsize(fp32) / 1e6:.1f} MB)")
    return destino


# ---------------------------------------------------------------- verificaciones de paridad (S5)
def paridad_tokenizer(carpeta_hf: str, textos: list[str]) -> float:
    """Fracción de textos con ids idénticos entre AutoTokenizer y el tokenizer ligero."""
    from transformers import AutoTokenizer
    hf = AutoTokenizer.from_pretrained(carpeta_hf)
    ligero = cargar_tokenizer(os.path.join(carpeta_hf, "tokenizer.json"))
    iguales = 0
    for t in textos:
        a = hf([t], truncation=True, max_length=MAX_LENGTH)["input_ids"][0]
        iguales += int([int(x) for x in a] == ids_de(ligero, t))
    return iguales / len(textos)


def paridad_predicciones(pred_a: list[int], pred_b: list[int]) -> float:
    return float(np.mean(np.array(pred_a) == np.array(pred_b)))


# ---------------------------------------------------------------- cascada
def tabla_umbrales(proba_local: np.ndarray, etiquetas: list[int], pred_nube: list[int] | None = None,
                   umbrales=None):
    """Para cada umbral: fracción a la nube, accuracy local en lo que se queda,
    y (si hay predicciones de la nube) accuracy del sistema."""
    import pandas as pd
    y = np.asarray(etiquetas)
    conf, pred = proba_local.max(-1), proba_local.argmax(-1)
    umbrales = umbrales if umbrales is not None else np.round(np.arange(0.0, 1.0001, 0.05), 2)
    filas = []
    for u in umbrales:
        local = conf >= u
        fila = {"umbral": float(u), "pct_nube": float(1 - local.mean()),
                "acc_local_aceptadas": float((pred[local] == y[local]).mean()) if local.any() else np.nan}
        if pred_nube is not None:
            pn = np.asarray(pred_nube)
            final = np.where(local, pred, pn)
            fila["acc_nube_en_derivadas"] = float((pn[~local] == y[~local]).mean()) if (~local).any() else np.nan
            fila["acc_sistema"] = float((final == y).mean())
        filas.append(fila)
    return pd.DataFrame(filas)


def elegir_umbral(tabla_val, acc_local_minima: float = 0.93, pct_nube_max: float = 0.15) -> dict:
    """Regla fijada ANTES de mirar el test (ADR-001): el umbral más bajo cuya accuracy
    local en validación cumpla acc_local_minima. Luego se verifica el tope de nube."""
    ok = tabla_val[tabla_val["acc_local_aceptadas"] >= acc_local_minima]
    if ok.empty:
        return {"umbral": None, "motivo": "ningún umbral cumple la accuracy local mínima"}
    fila = ok.sort_values("umbral").iloc[0]
    return {"umbral": float(fila["umbral"]), "pct_nube_val": float(fila["pct_nube"]),
            "acc_local_val": float(fila["acc_local_aceptadas"]),
            "cumple_tope_nube_en_val": bool(fila["pct_nube"] <= pct_nube_max)}
