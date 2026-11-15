import sys
import time
from pathlib import Path
import requests

DOWNLOADS = Path.home() / "Downloads"
OUT = Path(__file__).parent / "extracted"
OUT.mkdir(exist_ok=True)

PATTERNS = [
    "Formas Ben*.pdf",
    "Metodologias (1).pdf",
    "Estruturas e Modelos.pdf",
    "Oficina (construir).pdf",
    "Oficina (conduzir).pdf",
]

files = []
for pat in PATTERNS:
    matches = list(DOWNLOADS.glob(pat))
    if not matches:
        print(f"MISSING: {pat}", flush=True)
        continue
    files.append(matches[0])

for f in files:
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
    out_path = OUT / (f.stem + ".md")
    out_path.write_text(md, encoding="utf-8")
    print(f"DONE {f.name} -> {out_path.name} ({len(md)} chars, {dt:.1f}s, status={data.get('status')})", flush=True)
