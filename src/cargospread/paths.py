from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
MANUAL = ROOT / "data" / "manual"
PROCESSED = ROOT / "data" / "processed"
CONFIG = ROOT / "config"
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
FIGURES = RESULTS / "figures"
WEB = ROOT / "web"

for _p in (RAW, MANUAL, PROCESSED, TABLES, FIGURES, WEB):
    _p.mkdir(parents=True, exist_ok=True)
