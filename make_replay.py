"""Record real agent runs so the demo works offline. Run with your LLM env vars set for LLM-sourced recordings."""
import json, os
import agent, engine
from server import PRESETS
os.makedirs("replay", exist_ok=True)
for f in os.listdir("replay"):
    if f.endswith(".json"): os.remove(os.path.join("replay", f))
for p in PRESETS:
    spec = engine.parse_prompt(p["prompt"], p["topology"])
    evs = list(agent.run(spec, p["prompt"]))
    srcs = [e.get("source") for e in evs if "source" in e]
    json.dump(evs, open(f"replay/{spec['key']}.json", "w"))
    last = evs[-1]
    print(f"{p['id']:10s} sources={srcs} swaps {last['before']['swaps']}->{last['after']['swaps']} cx {last['before']['cx']}->{last['after']['cx']} "
          f"improved={last['improved']} stats={last['stats']}")
