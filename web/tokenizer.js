/*
 * tokenizer.js · Tokenizer BERT uncased (WordPiece) para el navegador.
 *
 * Réplica de la librería `tokenizers` de Hugging Face para el tokenizer.json de la
 * línea base (BertNormalizer + BertPreTokenizer + WordPiece + [CLS] ... [SEP]).
 * Es la "misma definición de la entrada" en Python y en el teléfono (S2, familia 2:
 * training-serving skew). La paridad se verifica contra ids generados en Python
 * (bench.json -> paridad) antes de confiar en cualquier número del navegador.
 */
(function (global) {
  "use strict";

  const RE_CONTROL = /[\p{Cc}\p{Cf}\p{Co}\p{Cn}\p{Cs}]/u;
  const RE_ESPACIO = /[\s\u0085]/u;
  const RE_MARCA = /\p{Mn}/u;
  const RE_PUNT_UNICODE = /\p{P}/u;

  function esEspacio(c) {
    return c === "\t" || c === "\n" || c === "\r" || RE_ESPACIO.test(c);
  }
  function esControl(c) {
    if (c === "\t" || c === "\n" || c === "\r") return false;
    return RE_CONTROL.test(c);
  }
  function esCJK(cp) {
    return (cp >= 0x4e00 && cp <= 0x9fff) || (cp >= 0x3400 && cp <= 0x4dbf) ||
      (cp >= 0x20000 && cp <= 0x2a6df) || (cp >= 0x2a700 && cp <= 0x2b73f) ||
      (cp >= 0x2b740 && cp <= 0x2b81f) || (cp >= 0x2b920 && cp <= 0x2ceaf) ||
      (cp >= 0xf900 && cp <= 0xfaff) || (cp >= 0x2f800 && cp <= 0x2fa1f);
  }
  function esPuntuacion(c) {
    const cp = c.codePointAt(0);
    if ((cp >= 33 && cp <= 47) || (cp >= 58 && cp <= 64) || (cp >= 91 && cp <= 96) || (cp >= 123 && cp <= 126)) return true;
    return RE_PUNT_UNICODE.test(c);
  }

  class BertTokenizer {
    /** @param {object} json contenido de tokenizer.json */
    constructor(json, maxLength) {
      const m = json.model;
      if (!m || m.type !== "WordPiece") throw new Error("Se esperaba un modelo WordPiece");
      this.vocab = new Map(Object.entries(m.vocab));
      this.unk = m.unk_token || "[UNK]";
      this.prefijo = m.continuing_subword_prefix || "##";
      this.maxCharsPalabra = m.max_input_chars_per_word || 100;
      const n = json.normalizer || {};
      this.lowercase = n.lowercase !== false;
      this.stripAccents = n.strip_accents === null || n.strip_accents === undefined ? this.lowercase : !!n.strip_accents;
      this.cleanText = n.clean_text !== false;
      this.cjk = n.handle_chinese_chars !== false;
      this.maxLength = maxLength || (json.truncation && json.truncation.max_length) || 64;
      this.idCLS = this.vocab.get("[CLS]");
      this.idSEP = this.vocab.get("[SEP]");
      this.idUNK = this.vocab.get(this.unk);
    }

    normalizar(texto) {
      let s = Array.from(texto);
      if (this.cleanText) {
        s = s.filter((c) => { const cp = c.codePointAt(0); return !(cp === 0 || cp === 0xfffd || esControl(c)); })
          .map((c) => (esEspacio(c) ? " " : c));
      }
      if (this.cjk) {
        s = s.flatMap((c) => (esCJK(c.codePointAt(0)) ? [" ", c, " "] : [c]));
      }
      let t = s.join("");
      if (this.stripAccents) {
        t = Array.from(t.normalize("NFD")).filter((c) => !RE_MARCA.test(c)).join("");
      }
      if (this.lowercase) {
        // carácter por carácter, como Rust (sin la regla contextual de la sigma final)
        t = Array.from(t).map((c) => c.toLowerCase()).join("");
      }
      return t;
    }

    preTokenizar(texto) {
      const palabras = [];
      let actual = "";
      for (const c of texto) {
        if (esEspacio(c)) {
          if (actual) { palabras.push(actual); actual = ""; }
        } else if (esPuntuacion(c)) {
          if (actual) { palabras.push(actual); actual = ""; }
          palabras.push(c);
        } else {
          actual += c;
        }
      }
      if (actual) palabras.push(actual);
      return palabras;
    }

    wordpiece(palabra) {
      const chars = Array.from(palabra);
      if (chars.length > this.maxCharsPalabra) return [this.idUNK];
      const ids = [];
      let inicio = 0;
      while (inicio < chars.length) {
        let fin = chars.length;
        let encontrado = null;
        while (inicio < fin) {
          let sub = chars.slice(inicio, fin).join("");
          if (inicio > 0) sub = this.prefijo + sub;
          if (this.vocab.has(sub)) { encontrado = this.vocab.get(sub); break; }
          fin -= 1;
        }
        if (encontrado === null) return [this.idUNK];
        ids.push(encontrado);
        inicio = fin;
      }
      return ids;
    }

    /** ids con [CLS] y [SEP], truncados a maxLength (estrategia LongestFirst con una sola secuencia) */
    codificar(texto) {
      const piezas = this.preTokenizar(this.normalizar(texto)).flatMap((p) => this.wordpiece(p));
      return [this.idCLS, ...piezas.slice(0, this.maxLength - 2), this.idSEP];
    }
  }

  global.BertTokenizer = BertTokenizer;
  if (typeof module !== "undefined" && module.exports) module.exports = { BertTokenizer };
})(typeof window !== "undefined" ? window : globalThis);
