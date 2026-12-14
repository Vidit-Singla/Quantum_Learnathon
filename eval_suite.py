"""Deterministic evaluation across the task suite (no LLM needed).
For every task x topology it reports: textbook routing cost, Qiskit's own best effort (free layout, level 3),
and the restructured circuit. Writes results.csv and prints a markdown table.
Run: python eval_suite.py"""
import csv, llm, agent, engine as E
def none(s, u): raise llm.NoLLM("eval is deterministic")
llm.call_llm = none
TASKS = ["3-qubit GHZ", "4-qubit GHZ", "5-qubit GHZ", "Bell pair on q0 and q3", "CNOT control q0 target q4", "Toffoli"]
TOPOS = ["linear", "ring", "t_shape", "star"]
rows = []
for t in TASKS:
    for topo in TOPOS:
        try: spec = E.parse_prompt(t, topo)
        except ValueError: continue
        last = list(agent.run(spec))[-1]; L = last["levers"]
        if L is None: continue          # textbook circuit already fits: no routing cost to study
        rows.append({"task": spec["key"], "topology": topo, "textbook_swaps": L["trivial_swaps"], "textbook_cx": L["trivial"],
                     "qiskit_best_cx": L["placement"], "restructured_cx": L["restructured"], "lever": L["lever"]})
with open("results.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("| task | topology | textbook SWAPs | textbook CNOTs | Qiskit best CNOTs | restructured CNOTs | cheapest lever |\n|---|---|---|---|---|---|---|")
for r in rows: print(f"| {r['task']} | {r['topology']} | {r['textbook_swaps']} | {r['textbook_cx']} | {r['qiskit_best_cx']} | {r['restructured_cx']} | {r['lever']} |")
from collections import Counter
print("\ncheapest lever across", len(rows), "cases:", dict(Counter(r["lever"] for r in rows)))
