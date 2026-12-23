"""Put each run's KV cache size (data/kv_cache_size.json, Dec 23) into data/skylight_loft_by_date.json; then build_skylight.py.
Runs with no saved read sizes (14 Prajna runs, the official RLM, a few old ones) get none and show a dash."""
import json
from pathlib import Path

H = Path(__file__).resolve().parent / "data"
f = H / "skylight_loft_by_date.json"
D, K = json.loads(f.read_text()), json.loads((H / "kv_cache_size.json").read_text())["runs"]
for r, v in D["runs"].items():
    v.pop("kv", None), v.pop("kv_about", None)
    if r in K:
        v["kv"] = K[r]["kv"]
        if "about" in K[r]:
            v["kv_about"] = K[r]["about"]
f.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
