"""Copies the pinned DictaBERT revision's Python files and README out of the Hugging Face cache into DEST, to be read
before trust_remote_code runs them (docs/plan-xref-nlp.md). From the repo root:
    uv run --directory nlp python copy_model_code.py DEST"""
import os
import shutil
import sys

from huggingface_hub import snapshot_download

REPO, REV = "dicta-il/dictabert-joint", "7b1256fc0846e22d1af431eae299e2dcecee2778"
path = snapshot_download(REPO, revision=REV, local_files_only=True)
dest = sys.argv[1]
os.makedirs(dest, exist_ok=True)
for name in sorted(os.listdir(path)):
    if name.endswith((".py", ".md", ".json")) and name != "tokenizer.json":
        shutil.copyfile(os.path.join(path, name), os.path.join(dest, name))
        print("copied", name)
