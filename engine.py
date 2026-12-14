"""LoopLens quantum engine: the deterministic source of truth.
The LLM only proposes circuits; everything here is verified by Qiskit.

Tasks: GHZ, Bell, CNOT, Toffoli on 3-6 qubits, parsed from a typed prompt.
Cost model: SWAPs are decomposed into 3 CNOTs everywhere (routing counts, noisy simulation),
so a SWAP is never under-priced."""
import re
from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Operator, Statevector, state_fidelity
from qiskit.transpiler import CouplingMap
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error

ONE_Q = ["h", "x", "y", "z", "s", "sdg", "t", "tdg", "rz", "sx", "p", "ry", "rx"]
BASIS_WITH_SWAP = ONE_Q + ["cx", "swap"]
BASIS_CX_ONLY = ONE_Q + ["cx"]
MIN_N, MAX_N = 3, 6

# ---------- topologies (undirected edge lists) ----------
def _t_shape(n):
    if n <= 3: return [(0, 1), (1, 2)][: max(0, n - 1)]
    return [(0, 1), (1, 2), (1, 3)] + [(k - 1, k) for k in range(4, n)]

TOPOLOGIES = {
    "linear":     lambda n: [(i, i + 1) for i in range(n - 1)],
    "ring":       lambda n: [(i, (i + 1) % n) for i in range(n)] if n > 2 else [(0, 1)],
    "t_shape":    _t_shape,
    "star":       lambda n: [(0, i) for i in range(1, n)],
    "all_to_all": lambda n: [(i, j) for i in range(n) for j in range(i + 1, n)],
}

def coupling_map(topology: str, n: int) -> CouplingMap:
    cm = CouplingMap()
    for i in range(n): cm.add_physical_qubit(i)
    for a, b in TOPOLOGIES[topology](n):
        cm.add_edge(a, b); cm.add_edge(b, a)
    return cm

# ---------- tasks and the typed-prompt parser ----------
def make_spec(kind: str, qubits: list, n: int, topology: str) -> dict:
    kind = kind.lower()
    names = {"ghz": lambda: f"Prepare the {n}-qubit GHZ state (|0...0> + |1...1>, up to global phase).",
             "bell": lambda: f"Prepare a Bell pair on q{qubits[0]} and q{qubits[1]} (all other qubits stay |0>).",
             "cx": lambda: f"Apply a CNOT with control q{qubits[0]} and target q{qubits[1]}.",
             "ccx": lambda: f"Apply a Toffoli (CCX) with controls q{qubits[0]}, q{qubits[1]} and target q{qubits[2]}."}
    probe = {"cx": qubits[:1], "ccx": qubits[:2]}.get(kind, [])   # input that makes the output informative
    return {"key": f"{kind}-{'-'.join(map(str, qubits))}-n{n}-{topology}", "kind": kind, "qubits": qubits, "n": n,
            "topology": topology, "edges": [list(e) for e in TOPOLOGIES[topology](n)], "task": names[kind](),
            "task_type": "unitary" if kind in ("cx", "ccx") else "state_prep", "probe": probe}

_TOPO_WORDS = [("t_shape", r"t[\s_-]*shape"), ("ring", r"\b(ring|cycle|circular)\b"), ("star", r"\bstar\b"),
               ("all_to_all", r"(all[\s_-]*to[\s_-]*all|fully[\s_-]*connected)"), ("linear", r"\b(linear|line|chain)\b")]

def parse_prompt(prompt: str, default_topology: str = "linear") -> dict:
    """Deterministic natural-language -> task spec. Raises ValueError with a friendly message."""
    text = (prompt or "").lower()
    topology = default_topology if default_topology in TOPOLOGIES else "linear"
    for name, pat in _TOPO_WORDS:
        if re.search(pat, text): topology = name; break
    explicit = [int(x) for x in re.findall(r"\bq\s*(\d)", text)]
    nm = re.search(r"(\d)\s*-?\s*qubit", text) or re.search(r"ghz\s*-?\s*(\d)", text)
    n = int(nm.group(1)) if nm else None
    if re.search(r"toffoli|ccx|ccnot", text): kind = "ccx"
    elif re.search(r"cnot|\bcx\b|controlled[\s-]*not", text): kind = "cx"
    elif re.search(r"\bbell\b|\bepr\b", text): kind = "bell"
    elif re.search(r"ghz|qubit|entangle", text): kind = "ghz"
    else: raise ValueError("I could not find a task. Try: GHZ state, Bell pair, CNOT, or Toffoli (e.g. \"4-qubit GHZ on a ring\").")
    need = {"ccx": 3, "cx": 2, "bell": 2}.get(kind)
    if kind == "ghz":
        n = n or 4; qubits = list(range(n))
    else:
        if len(explicit) >= need: qubits = explicit[:need]
        else:
            m = re.search(r"control\D*(\d)\D+target\D*(\d)", text)
            if m and need == 2: qubits = [int(m.group(1)), int(m.group(2))]
            elif n or kind == "ccx": qubits = [0, 1, 2] if kind == "ccx" else [0, (n or 4) - 1]
            else: qubits = [0, 3]
        n = max(n or 0, max(qubits) + 1, 3 if kind != "ghz" else 3)
    if len(set(qubits)) != len(qubits): raise ValueError("a gate cannot use the same qubit twice")
    if not MIN_N <= n <= MAX_N:
        raise ValueError(f"LoopLens supports {MIN_N} to {MAX_N} qubits (asked for {n})")
    return make_spec(kind, qubits, n, topology)

# ---------- targets and the verifier gate ----------
def build_target(spec: dict) -> QuantumCircuit:
    c, q, k = QuantumCircuit(spec["n"]), spec["qubits"], spec["kind"]
    if k == "ghz":
        c.h(q[0]); [c.cx(a, b) for a, b in zip(q, q[1:])]
    elif k == "bell": c.h(q[0]); c.cx(q[0], q[1])
    elif k == "cx": c.cx(q[0], q[1])
    elif k == "ccx": c.ccx(q[0], q[1], q[2])
    return c

def verify(spec: dict, circ: QuantumCircuit, tol=1e-9) -> dict:
    """State tasks: statevector fidelity. Gate tasks: unitary equivalence up to global phase."""
    target = build_target(spec)
    if spec["task_type"] == "state_prep":
        f = float(state_fidelity(Statevector(circ), Statevector(target)))
        return {"mode": "statevector", "passed": f > 1 - tol, "fidelity": round(f, 6)}
    ok = bool(Operator(circ).equiv(Operator(target)))
    return {"mode": "unitary", "passed": ok, "fidelity": 1.0 if ok else None}

# ---------- deterministic synthesis (rule-based fallback and ground truth) ----------
def textbook_gates(spec: dict) -> list:
    """The standard textbook circuit, written as if every qubit could talk to every other."""
    q, k = spec["qubits"], spec["kind"]
    if k == "ghz": return [{"g": "h", "q": [q[0]]}] + [{"g": "cx", "q": [q[0], x]} for x in q[1:]]
    if k == "bell": return [{"g": "h", "q": [q[0]]}, {"g": "cx", "q": [q[0], q[1]]}]
    if k == "cx": return [{"g": "cx", "q": [q[0], q[1]]}]
    return [{"g": "ccx", "q": q[:3]}]

def _ladder(L: int) -> list:
    """CX pairs (path-local) giving CNOT(0 -> L-1) along a path with NO swaps; intermediates restored."""
    if L == 2: return [(0, 1)]
    up = lambda a: [(i, i + 1) for i in range(a, L - 1)]
    down = lambda hi, lo: [(i, i + 1) for i in range(hi, lo - 1, -1)]
    return up(0) + down(L - 3, 0) + up(1) + down(L - 3, 1)

def _shortest_path(edges, n, a, b):
    adj = {i: [] for i in range(n)}
    for x, y in edges: adj[x].append(y); adj[y].append(x)
    prev, queue = {a: None}, [a]
    while queue:
        u = queue.pop(0)
        for v in adj[u]:
            if v not in prev: prev[v] = u; queue.append(v)
    path, node = [], b
    while node is not None: path.append(node); node = prev.get(node)
    return path[::-1]

def aware_gates(spec: dict):
    """A circuit that only uses coupling-map edges, or None if no such rewrite is known."""
    q, k, n, edges = spec["qubits"], spec["kind"], spec["n"], spec["edges"]
    if k == "ghz":
        adj = {i: set() for i in range(n)}
        for a, b in edges: adj[a].add(b); adj[b].add(a)
        root = max(q, key=lambda x: len(adj[x]))
        gates, seen, queue = [{"g": "h", "q": [root]}], {root}, [root]
        while queue:
            u = queue.pop(0)
            for v in sorted(adj[u]):
                if v not in seen: seen.add(v); queue.append(v); gates.append({"g": "cx", "q": [u, v]})
        return gates
    if k in ("bell", "cx"):
        path = _shortest_path(edges, n, q[0], q[1])
        pre = [{"g": "h", "q": [q[0]]}] if k == "bell" else []
        return pre + [{"g": "cx", "q": [path[a], path[b]]} for a, b in _ladder(len(path))]
    return None   # Toffoli: no SWAP-free rewrite exists without ancillas

# ---------- hardware analysis ----------
def count_ops(c: QuantumCircuit) -> dict:
    ops = c.count_ops()
    return {"swaps": ops.get("swap", 0), "cx": ops.get("cx", 0),
            "two_qubit": sum(1 for i in c.data if len(i.qubits) == 2), "depth": c.depth()}

def route(circ: QuantumCircuit, topology: str, pin_layout=True, seed=7) -> dict:
    """Route onto the coupling map. SWAPs stay explicit for display; `physical` has them as 3 CNOTs.
    3-qubit gates (CCX) are unrolled first, so their real cost is counted."""
    n = circ.num_qubits; cm = coupling_map(topology, n)
    routed = transpile(circ, coupling_map=cm, basis_gates=BASIS_WITH_SWAP,
                       initial_layout=list(range(n)) if pin_layout else None,
                       optimization_level=0 if pin_layout else 1,
                       routing_method="basic" if pin_layout else "sabre", seed_transpiler=seed)
    physical = transpile(routed, basis_gates=BASIS_CX_ONLY, optimization_level=0)
    return {"routed": routed, "physical": physical, "logical": count_ops(circ),
            "routed_metrics": count_ops(routed), "physical_cx": count_ops(physical)["cx"],
            "depth": physical.depth()}

def probed(circ: QuantumCircuit, spec: dict) -> QuantumCircuit:
    """Prefix X gates so a gate task has an informative input (e.g. Toffoli with both controls = 1)."""
    if not spec["probe"]: return circ
    c = QuantumCircuit(circ.num_qubits)
    for q in spec["probe"]: c.x(q)
    return c.compose(circ)

# ---------- noisy fidelity ----------
def _noisy_probs(physical: QuantumCircuit, p2, p1, shots):
    nm = NoiseModel()
    if p2 > 0: nm.add_all_qubit_quantum_error(depolarizing_error(p2, 2), ["cx"])
    if p1 > 0: nm.add_all_qubit_quantum_error(depolarizing_error(p1, 1), ONE_Q)
    c = physical.copy(); c.measure_all()
    sim = AerSimulator(noise_model=nm)
    counts = sim.run(transpile(c, basis_gates=BASIS_CX_ONLY, optimization_level=0),
                     shots=shots, seed_simulator=11).result().get_counts()
    tot = sum(counts.values())
    return {k.replace(" ", ""): v / tot for k, v in counts.items()}

def _hellinger(ideal: dict, noisy: dict) -> float:
    bc = sum((ideal.get(k, 0) * noisy.get(k, 0)) ** 0.5 for k in set(ideal) | set(noisy))
    return round(float(bc) ** 2, 4)

def noisy_fidelity(physical: QuantumCircuit, p2=0.02, p1=0.002, shots=4000) -> float:
    """Hellinger fidelity of noisy vs ideal output of the SAME physical circuit (so it measures noise only)."""
    return _hellinger(Statevector(physical).probabilities_dict(), _noisy_probs(physical, p2, p1, shots))

def metrics_for(spec: dict, circ: QuantumCircuit, topology: str) -> tuple:
    """(route result, metrics dict) for a candidate circuit. One place, same rules for every pass."""
    r = route(circ, topology)
    rp = r if not spec["probe"] else route(probed(circ, spec), topology)
    m = {"swaps": r["routed_metrics"]["swaps"], "cx": r["physical_cx"], "depth": r["depth"],
         "noisy_fidelity": noisy_fidelity(rp["physical"])}
    return r, m

# ---------- Two levers: Qiskit's own best effort vs restructuring ----------
def best_placement(circ: QuantumCircuit, topology: str, seeds=range(6)) -> dict:
    """What plain transpile() achieves with a freely chosen layout at optimization level 3
    (best of several seeds). This is the baseline a judge would try first."""
    n = circ.num_qubits; cm = coupling_map(topology, n); best = None
    for sd in seeds:
        r = transpile(circ, coupling_map=cm, basis_gates=BASIS_WITH_SWAP, optimization_level=3, seed_transpiler=sd)
        p = transpile(r, basis_gates=BASIS_CX_ONLY, optimization_level=0)
        cand = {"swaps": r.count_ops().get("swap", 0), "cx": p.count_ops().get("cx", 0)}
        if best is None or (cand["cx"], cand["swaps"]) < (best["cx"], best["swaps"]): best = cand
    return best

def lever_analysis(trivial: dict, placement: dict, restructured: dict) -> dict:
    """Which lever is cheapest in PHYSICAL CNOTs? Fewer SWAPs is not automatically cheaper."""
    t, p, r = trivial["cx"], placement["cx"], restructured["cx"]
    cn = lambda k: f"{k} CNOT" + ("" if k == 1 else "s")
    base = {"trivial": t, "placement": p, "restructured": r,
            "trivial_swaps": trivial["swaps"], "placement_swaps": placement["swaps"], "restructured_swaps": restructured["swaps"]}
    if trivial["swaps"] == 0:
        return {**base, "lever": "none", "verdict": "The textbook circuit already fits this hardware: no SWAPs needed."}
    if min(p, r) >= t:
        return {**base, "lever": "neither", "verdict":
                f"Routing with SWAPs is already the cheapest option here ({cn(t)}). Neither remapping the qubits nor "
                f"restructuring the circuit beats it, so fewer SWAPs would not mean a cheaper circuit."}
    if p <= r:
        return {**base, "lever": "placement", "verdict":
                f"Qiskit's own optimizer already gets this to {cn(p)} by choosing which physical qubit holds which logical "
                f"qubit. The circuit itself does not need to change."}
    return {**base, "lever": "restructure", "verdict":
            f"Qiskit's own optimizer leaves {cn(p)}. Restructuring the circuit so every CNOT sits on a coupling edge "
            f"brings it to {cn(r)}."}


# ---------- In-browser simulation lab ----------
SIM_GATES = {"h", "x", "y", "z", "s", "sdg", "t", "tdg", "cx", "swap"}
SWEEP = [0.0, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.06, 0.08]

def circuit_from_ops(ops: list, n: int) -> QuantumCircuit:
    if not isinstance(ops, list) or len(ops) > 400: raise ValueError("bad circuit")
    c = QuantumCircuit(n)
    for o in ops:
        g, q = str(o["g"]), [int(i) for i in o["q"]]
        arity = 2 if g in ("cx", "swap") else 1
        if g not in SIM_GATES or len(q) != arity or len(set(q)) != arity or any(not 0 <= i < n for i in q):
            raise ValueError(f"cannot simulate gate {o}")
        getattr(c, g)(*q)
    return c

def simulate_lab(spec: dict, ops_pair: list, p2: float, shots=2000) -> dict:
    """Run both circuits on the noisy simulator: fidelity-vs-noise curve plus outcome histograms at `p2`."""
    out = {"p2": SWEEP, "curves": [], "hist": [], "fid_at": [], "cx": []}
    for ops in ops_pair:
        phys = transpile(probed(circuit_from_ops(ops, spec["n"]), spec), basis_gates=BASIS_CX_ONLY, optimization_level=0)
        out["cx"].append(count_ops(phys)["cx"])
        out["curves"].append([noisy_fidelity(phys, p2=p, shots=shots) for p in SWEEP])
        ideal = Statevector(phys).probabilities_dict(); noisy = _noisy_probs(phys, p2, 0.002, shots)
        out["fid_at"].append(_hellinger(ideal, noisy))
        top = sorted(set(ideal) | set(noisy), key=lambda k: -max(ideal.get(k, 0), noisy.get(k, 0)))[:6]
        out["hist"].append([{"state": str(k), "ideal": round(float(ideal.get(k, 0)), 4), "noisy": round(float(noisy.get(k, 0)), 4)} for k in top])
    return out
