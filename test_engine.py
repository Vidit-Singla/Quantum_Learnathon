"""Engine self-checks. Run: python test_engine.py"""
from qiskit import QuantumCircuit
from qiskit.quantum_info import Operator
import engine as E

# 1. SWAP ladder is a genuine SWAP-free CNOT for path lengths 2..7
for L in range(2, 8):
    c = QuantumCircuit(L)
    for a, b in E._ladder(L): c.cx(a, b)
    t = QuantumCircuit(L); t.cx(0, L - 1)
    assert Operator(c).equiv(Operator(t)), f"ladder wrong for L={L}"

# 2. Every task: textbook circuit verifies; aware circuit (when it exists) verifies and uses only coupling edges
for p, topo in [("4-qubit GHZ", "t_shape"), ("5-qubit GHZ", "linear"), ("Bell pair on q0 and q3", "linear"),
                ("CNOT control q0 target q4", "linear"), ("Toffoli", "linear")]:
    spec = E.parse_prompt(p, topo)
    from agent import build
    c1 = build(E.textbook_gates(spec), spec["n"]); assert E.verify(spec, c1)["passed"], spec["key"]
    g = E.aware_gates(spec)
    if g:
        c2 = build(g, spec["n"]); assert E.verify(spec, c2)["passed"], spec["key"]
        real = {tuple(sorted(e)) for e in spec["edges"]}
        assert all(tuple(sorted(x["q"])) in real for x in g if x["g"] == "cx"), f"{spec['key']} uses a non-edge"

# 3. Verifier rejects a wrong state and a wrong gate
spec = E.parse_prompt("4-qubit GHZ", "linear")
bad = QuantumCircuit(4); bad.h(0); bad.cx(0, 1)
assert not E.verify(spec, bad)["passed"]
spec = E.parse_prompt("Toffoli", "linear")
bad = QuantumCircuit(3); bad.cx(0, 2)
assert not E.verify(spec, bad)["passed"]

# 4. Cost model: SWAPs are priced as 3 CNOTs; physical CNOTs = logical + 3*swaps for CX-only circuits
spec = E.parse_prompt("3-qubit GHZ", "linear")
r = E.route(build(E.textbook_gates(spec), 3), "linear")
assert r["routed_metrics"]["swaps"] == 1 and r["physical_cx"] == 2 + 3 * 1 == 5

# 5. Toffoli is NOT free: its real cost (decomposed CNOTs plus routing) is counted, and noise is applied
spec = E.parse_prompt("Toffoli", "linear")
c = build(E.textbook_gates(spec), 3)
r, m = E.metrics_for(spec, c, "linear")
assert m["cx"] >= 6, f"Toffoli must cost at least its 6 CNOTs, got {m['cx']}"
assert m["noisy_fidelity"] < 0.999, "Toffoli must show noise (a probe input makes it observable)"

# 6. Parser
assert E.parse_prompt("Prepare a 4-qubit GHZ state on a T-shaped coupling map", "linear")["topology"] == "t_shape"
assert E.parse_prompt("CNOT control q1 target q3", "linear")["qubits"] == [1, 3]
for bad_prompt in ["make me a sandwich", "2-qubit ghz", "9-qubit ghz"]:
    try: E.parse_prompt(bad_prompt, "linear"); raise AssertionError(f"should reject {bad_prompt!r}")
    except ValueError: pass

# 7. Lever logic
assert E.lever_analysis({"swaps": 1, "cx": 5}, {"swaps": 0, "cx": 2}, {"swaps": 0, "cx": 2})["lever"] == "placement"
assert E.lever_analysis({"swaps": 1, "cx": 6}, {"swaps": 1, "cx": 6}, {"swaps": 0, "cx": 3})["lever"] == "restructure"
assert E.lever_analysis({"swaps": 2, "cx": 7}, {"swaps": 2, "cx": 7}, {"swaps": 0, "cx": 8})["lever"] == "neither"
# 8. Simulation lab: noise hurts, the SWAP-free circuit survives better, and the Toffoli probe is informative
import agent, llm
def _none(s, u): raise llm.NoLLM("x")
llm.call_llm = _none
evs = list(agent.run(E.parse_prompt("4-qubit GHZ", "ring")))
o = {e["pass"]: e["routed"] for e in evs if e["stage"] == "analyze"}
lab = E.simulate_lab(E.parse_prompt("4-qubit GHZ", "ring"), [o[1], o[2]], 0.02)
assert lab["curves"][0][0] > 0.98 and lab["curves"][0][-1] < lab["curves"][0][0], "fidelity must fall as noise rises"
assert lab["curves"][1][-1] > lab["curves"][0][-1], "fewer CNOTs must survive more noise"
tspec = E.parse_prompt("Toffoli", "linear")
evs = list(agent.run(tspec)); o1 = [e for e in evs if e["stage"] == "analyze"][0]["routed"]
assert E.simulate_lab(tspec, [o1, o1], 0.0)["hist"][0][0]["state"] == "111", "Toffoli probe must flip the target"
try: E.circuit_from_ops([{"g": "os.system", "q": [0]}], 3); raise AssertionError("should reject unknown gates")
except ValueError: pass
print("ALL ENGINE CHECKS PASSED")
