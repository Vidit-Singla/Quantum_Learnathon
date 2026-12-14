"""Faithfulness check over recorded runs: every SWAP/CNOT count, coupling edge and qubit index quoted in the
explanation must match Qiskit's record for that run. Run: python eval_faithfulness.py"""
import json, os, sys
from agent import faithful
bad_runs, total = 0, 0
for f in sorted(os.listdir("replay")):
    if not f.endswith(".json"): continue
    evs = json.load(open(f"replay/{f}")); plan = evs[0]; last = evs[-1]
    b, a = last["before"], last["after"]
    truth = {"swaps": {b["swaps"], a["swaps"]}, "cx": {b["cx"], a["cx"]}}
    L = last.get("levers")          # Qiskit's lever analysis is ground truth too
    if L:
        truth["cx"] |= {L["trivial"], L["placement"], L["restructured"]}
        truth["swaps"] |= {L["trivial_swaps"], L["placement_swaps"], L["restructured_swaps"]}
    fc = faithful(last["why"], truth, plan["edges"], plan["n"])
    total += 1; bad_runs += (not fc["passed"])
    print(f"[{'PASS' if fc['passed'] else 'FAIL'}] {f}  source={last['source']}  caught={last['stats'].get('caught', 0)}  "
          f"blocked_unfaithful={'unfaithful_blocked' in last['stats']}" + ("" if fc["passed"] else f"  mismatches={fc['mismatches']}"))
print(f"\n{total - bad_runs}/{total} explanations faithful")
sys.exit(1 if bad_runs else 0)
