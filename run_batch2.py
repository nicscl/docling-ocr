import os
import time
from pathlib import Path
import requests

DOWNLOADS = Path.home() / "Downloads"
OUT = Path(__file__).parent / "extracted"
OUT.mkdir(exist_ok=True)

WANTED_KEYWORDS = [
    ("metodologias",),
    ("formas", "ben"),
    ("estruturas", "modelos"),
    ("oficina", "construir"),
    ("oficina", "conduzir"),
]

all_pdfs = [f for f in os.listdir(DOWNLOADS) if f.lower().endswith(".pdf")]
files = []
for kws in WANTED_KEYWORDS:
    matches = [f for f in all_pdfs if all(k in f.lower() for k in kws)]
    if not matches:
        print(f"MISSING: {kws}", flush=True)
        continue
    files.append(DOWNLOADS / matches[0])

for f in files:
    out_path = OUT / (f.stem + ".md")
    if out_path.exists():
        print(f"SKIP {f.name} (already extracted)", flush=True)
        continue
    t0 = time.time()
    print(f"START {f.name} ({f.stat().st_size/1e6:.1f} MB)", flush=True)
    with open(f, "rb") as fp:
        r = requests.post(
            "http://127.0.0.1:5050/upload",
            files={"file": (f.name, fp, "application/pdf")},
            timeout=1800,
        )
    dt = time.time() - t0
    if r.status_code != 200:
        print(f"FAIL {f.name} {r.status_code} {r.text[:200]}", flush=True)
        continue
    data = r.json()
    md = data.get("markdown", "")
    out_path.write_text(md, encoding="utf-8")
    print(f"DONE {f.name} -> {out_path.name} ({len(md)} chars, {dt:.1f}s, status={data.get('status')})", flush=True)
