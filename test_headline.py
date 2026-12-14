from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from engine import *
ghz = Statevector.from_label("000")
ghz = (Statevector.from_label("000").evolve(QuantumCircuit(3)))
t = QuantumCircuit(3); t.h(0); t.cx(0,1); t.cx(1,2); target = Statevector(t)
star = QuantumCircuit(3); star.h(0); star.cx(0,1); star.cx(0,2)
chain = t
for name, c in [("star", star), ("chain", chain)]:
    v = verify_state(c, target); r = route(c, "linear")
    print(name, v, "logical", r["logical"]["two_qubit"], "swaps", r["routed_metrics"]["swaps"],
          "physical_cx", r["physical_cx"], "noisy_F", noisy_fidelity(r["physical"], target))
