"""DictaBERT, the Hebrew model the circle (°) links use (docs/plan-xref-nlp.md, plan-xref-nlp-build.md): loading it at
the pinned revision, offline, and reading one circle word in its paragraph. Shared by xref_read.py (the build step)
and xref_experiment.py. Importing it sets up parser/src on sys.path (webber: the standard library only)."""
import hashlib
import os
import sys

os.environ["HF_HUB_OFFLINE"] = "1"          # the model is in the cache; nothing goes out (plan: security)
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
REPO, REV = "dicta-il/dictabert-joint", "7b1256fc0846e22d1af431eae299e2dcecee2778"
HERE = os.path.dirname(os.path.abspath(__file__))
PARSER = os.path.join(HERE, "..", "parser")
sys.path.insert(0, os.path.join(PARSER, "src"))
import webber  # noqa: E402

MAX_PIECES = 400                             # wordpieces sent at once (the model reads at most 512, cuts silently)
BATCH = 8                                    # 16 ran out of memory near the end (the longest strings), 26/11


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


class Model:
    def __init__(self):
        import torch
        import transformers
        from transformers import AutoModel, AutoTokenizer
        self.torch = torch
        self.version = transformers.__version__
        self.tok = AutoTokenizer.from_pretrained(REPO, revision=REV)
        self.model = AutoModel.from_pretrained(REPO, revision=REV, code_revision=REV, trust_remote_code=True,
                                               use_safetensors=True, do_syntax=False, do_ner=False)
        self.model.eval()

    def pieces(self, s):
        return len(self.tok(s)["input_ids"])

    def predict(self, sents):
        with self.torch.no_grad():
            return self.model.predict(sents, self.tok, compute_syntax_mst=None, output_style="json")


def window(m, para, s, e, memo):
    """the string sent for the word at para[s:e], and the span in it: the whole paragraph when it fits, else whole
    words around the word, at most MAX_PIECES wordpieces (R2.2)"""
    if para not in memo:
        memo[para] = m.pieces(para) <= MAX_PIECES
    if memo[para]:
        return para, s, e
    w = 1500
    while True:
        a, b = max(0, s - w), min(len(para), e + w)
        if a > 0:
            sp = para.find(" ", a)
            a = sp + 1 if 0 <= sp < s else a
        if b < len(para):
            sp = para.rfind(" ", e, b)
            b = sp if sp >= e else b
        win = para[a:b]
        if m.pieces(win) <= MAX_PIECES or w < 40:
            return win, s - a, e - a
        w = int(w * 0.75)


def reading_of(out, s, e, word):
    """the model's reading of the word at [s, e) of the string it read: the first word's prefix letters (None: no
    decision) and each word's lemma (None: no information), aligned with webber.normalize(word); or a reason"""
    toks = [t for t in out["tokens"] if t["offsets"]["end"] > s and t["offsets"]["start"] < e]
    if not toks or toks[0]["offsets"]["start"] != s or toks[-1]["offsets"]["end"] != e:
        return None, "unmapped"
    norm = webber.normalize(word)
    words = [t for t in toks if any(ch.isalpha() for ch in t["token"])]
    if [webber.normalize(t["token"]) for t in words] != [[x] for x in norm]:
        return None, "misaligned"
    lemmas = []
    for t, n in zip(words, norm):
        lx = webber.normalize(t.get("lex") or "")
        lemmas.append(None if t.get("lex") in (None, "[BLANK]") or len(lx) != 1 or lx[0] == n else lx[0])
    seg = words[0].get("seg") or [words[0]["token"]]
    if len(seg) > 1:
        p = "".join(webber.normalize(seg[0]))
        rest = "".join(webber.normalize(seg[1]))
        prefix = p if p + rest == norm[0] else None
    else:
        prefix = ""
    return dict(prefix=prefix, lemmas=lemmas, seg=seg, lex=[t.get("lex") for t in words]), None
