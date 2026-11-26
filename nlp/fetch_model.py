"""Downloads DictaBERT's joint model (dicta-il/dictabert-joint) into the Hugging Face cache, without running any of
its code, and prints the revision (commit hash) to pin and the model's Python files to read before the first run
(docs/plan-xref-nlp.md: trust_remote_code runs them). From the repo root:
    uv run --directory nlp python fetch_model.py [REVISION]"""
import os
import sys

from huggingface_hub import HfApi, snapshot_download

REPO = "dicta-il/dictabert-joint"
rev = sys.argv[1] if len(sys.argv) > 1 else None
info = HfApi().model_info(REPO, revision=rev)
print("revision:", info.sha)
path = snapshot_download(REPO, revision=info.sha)
print("files in", path)
for name in sorted(os.listdir(path)):
    p = os.path.join(path, name)
    print("  %-40s %10d bytes" % (name, os.path.getsize(p)))
