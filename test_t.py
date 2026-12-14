from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from engine import *
# GHZ-4 on T-map: edges 0-1, 1-2, 1-3 (qubit 1 is the hub)
chain = QuantumCircuit(4); chain.h(0); chain.cx(0,1); chain.cx(1,2); chain.cx(2,3)   # textbook ladder
star_hub = QuantumCircuit(4); star_hub.h(1); star_hub.cx(1,0); star_hub.cx(1,2); star_hub.cx(1,3)  # hub-centred
target = Statevector(chain)
for name,c in [("ladder",chain),("hub",star_hub)]:
    r = route(c,"t_shape")
    print(name,"swaps",r["routed_metrics"]["swaps"],"phys_cx",r["physical_cx"],"noisy_F",noisy_fidelity(r["physical"],target))
