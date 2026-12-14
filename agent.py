"""LoopLens agent: Plan -> Generate -> Verify -> Analyze -> Refine.
The LLM only proposes JSON gate lists. Qiskit verifies every proposal and is the only source of truth.
Counting rules: a 'verifier catch' is ONLY an invalid or wrong circuit. API errors and valid-but-not-cheaper
proposals are tracked separately, so the headline metric is not inflated."""
import re
from qiskit import QuantumCircuit
import engine as E
import llm

ALLOWED = {"h": 1, "x": 1, "y": 1, "z": 1, "s": 1, "sdg": 1, "t": 1, "tdg": 1, "cx": 2, "cz": 2, "swap": 2, "ccx": 3}
MAX_REPAIRS = 2

def build(gates, n):
    if not isinstance(gates, list) or not gates: raise ValueError("gate list is empty or not a list")
    c = QuantumCircuit(n)
    for g in gates:
        try: name, q = str(g["g"]).lower(), [int(i) for i in g["q"]]
        except Exception: raise ValueError(f"bad gate entry {g!r}")
        if name not in ALLOWED or len(q) != ALLOWED[name] or any(not 0 <= i < n for i in q) or len(set(q)) != len(q):
            raise ValueError(f"illegal gate {g}")
        getattr(c, name)(*q)
    return c

def ops(c):
    return [{"g": i.operation.name, "q": [c.find_bit(q).index for q in i.qubits]} for i in c.data]

def ask(system, user, stats):
    """One LLM call -> gate list, or None (and a recorded reason) if the LLM is unavailable or malformed."""
    try:
        r = llm.call_llm(system, user)
        g = r.get("gates") or next((v for v in r.values() if isinstance(v, list)), None)
        if not g: raise ValueError(f"no gate list in reply (keys={list(r)})")
        return g
    except Exception as e:
        stats["llm_error"] = str(e)[:90]; return None

def edges_ok(text, edges, n):
    """Qubit indices and coupling edges quoted in the text must exist."""
    bad = []
    real = {tuple(sorted(e)) for e in edges}
    for a, b in re.findall(r"[\[\(]\s*(\d+)\s*,\s*(\d+)\s*[\]\)]", text):
        if tuple(sorted((int(a), int(b)))) not in real: bad.append(f"edge ({a},{b})")
    for q in re.findall(r"\bq(\d+)\b", text):
        if int(q) >= n: bad.append(f"q{q}")
    return bad

def faithful(text, truth, edges, n):
    """Every number next to SWAP/CNOT, every quoted edge and every qubit index must match Qiskit's record."""
    bad = []
    for num, word in re.findall(r"(\d+)\s*(SWAPs?|CNOTs?)", text, re.I):
        if int(num) not in truth["swaps" if word.lower().startswith("swap") else "cx"]: bad.append(f"{num} {word}")
    bad += edges_ok(text, edges, n)
    return {"passed": not bad, "mismatches": bad}

SYS1 = ('You write quantum circuits as JSON: {"gates":[{"g":"h","q":[0]},{"g":"cx","q":[0,1]}]}. '
        "Allowed gates: h,x,y,z,s,sdg,t,tdg,cx,cz,swap,ccx. You know NOTHING about hardware: assume any two qubits can "
        "interact. Write the standard textbook circuit.")
SYS2 = ("Rewrite the circuit so it needs FEWER physical CNOTs on the given coupling map while implementing exactly the SAME "
        'task. Reply as {"gates": [...]} using exactly the key gates, same gate set. Prefer 2-qubit gates on coupling edges. '
        "If you believe no cheaper circuit exists, return the original gates.")

def propose_valid(spec, system, user, fallback, stats, accept=None):
    """LLM proposal with repair: invalid -> counted as a verifier catch, feedback, retry. Falls back to rules."""
    feedback = ""
    for attempt in range(1 + MAX_REPAIRS):
        g = ask(system, user + feedback, stats)
        if g is None: break                                   # LLM unavailable: not a verifier catch
        try:
            c = build(g, spec["n"]); v = E.verify(spec, c)
            if not v["passed"]: raise ValueError(f"wrong result ({v})")
            if accept:
                ok, why = accept(c)
                if not ok: stats["not_better"] = stats.get("not_better", 0) + 1; feedback = f" Your last attempt {g} was valid but {why} Try again."; continue
            return g, c, v, "llm"
        except ValueError as e:
            stats["caught"] += 1; feedback = f" Your last attempt {g} was rejected by the verifier: {e}. Fix it."
            yield_rejected = {"stage": "verify", "pass": spec.get("_pass", 1), "verifier": {"mode": "n/a", "passed": False, "fidelity": None}, "rejected": g}
            stats.setdefault("_rejections", []).append(yield_rejected)
    c = build(fallback, spec["n"]); return fallback, c, E.verify(spec, c), "fallback"

def run(spec: dict, prompt: str = ""):
    n, topo, edges = spec["n"], spec["topology"], spec["edges"]; stats = {"caught": 0}
    yield {"stage": "plan", "goal": spec["task"], "n": n, "kind": spec["kind"], "topology": topo, "edges": edges,
           "prompt": prompt or spec["task"]}

    # ---- Pass 1: hardware-blind textbook circuit ----
    spec["_pass"] = 1
    gates, c1, v1, src = propose_valid(spec, SYS1, f"{spec['task']} Qubits: {n}", E.textbook_gates(spec), stats)
    for r in stats.pop("_rejections", []): yield r
    yield {"stage": "generate", "source": src, "gates": gates}
    r1, m1 = E.metrics_for(spec, c1, topo)
    yield {"stage": "verify", "pass": 1, "verifier": v1}
    yield {"stage": "analyze", "pass": 1, "metrics": m1, "edges": edges, "routed": ops(r1["routed"]),
           "swap_edges": [o["q"] for o in ops(r1["routed"]) if o["g"] == "swap"]}
    if m1["swaps"] == 0:
        yield {"stage": "refine", "source": "none", "gates": gates, "before": m1, "after": m1, "stats": stats, "improved": False,
               "why": f"Pass 1 already needs 0 SWAPs on the {topo} map, so there is nothing to refine.", "levers": None}
        return

    # ---- Pass 2: restructure; must be valid AND cheaper in physical CNOTs ----
    def cheaper(c):
        _, m = E.metrics_for(spec, c, topo)
        return (m["cx"] < m1["cx"]), f"not cheaper ({m['cx']} physical CNOTs vs {m1['cx']})."
    deterministic = E.aware_gates(spec)
    spec["_pass"] = 2
    usr = (f"Task: {spec['task']} Qubits: {n}. Coupling edges: {edges}. Previous circuit: {gates} needed {m1['swaps']} SWAPs "
           f"and {m1['cx']} physical CNOTs (Qiskit ground truth).")
    g2, c2, v2, src2 = propose_valid(spec, SYS2, usr, deterministic or gates, stats, accept=cheaper)
    for r in stats.pop("_rejections", []): yield r
    r2, m2 = E.metrics_for(spec, c2, topo)
    improved = m2["cx"] < m1["cx"]
    yield {"stage": "verify", "pass": 2, "verifier": v2}
    yield {"stage": "analyze", "pass": 2, "metrics": m2, "edges": edges, "routed": ops(r2["routed"]),
           "swap_edges": [o["q"] for o in ops(r2["routed"]) if o["g"] == "swap"]}

    levers = E.lever_analysis(m1, E.best_placement(c1, topo), m2)
    if improved:
        why = (f"Pass 1 used {m1['swaps']} SWAPs ({m1['cx']} CNOTs after routing); pass 2 used {m2['swaps']} SWAPs "
               f"({m2['cx']} CNOTs) by entangling only along coupling-map edges.")
    else:
        head = ("No SWAP-free rewrite is known for this task (a Toffoli needs all three qubits to interact). "
                if deterministic is None else
                f"Restructuring did not help: the routed textbook circuit needs {m1['cx']} CNOTs and the best rewrite needs {m2['cx']}. ")
        why = head + levers["verdict"]
    deg = {i: sum(i in e for e in edges) for i in range(n)}
    try:
        r = llm.call_llm("Teach a student in 2-3 sentences what this comparison shows. Name the coupling edges or qubits involved, and "
                         'cite SWAP and CNOT counts exactly. Do not claim the second circuit is better unless improved is true. '
                         'Reply {"why": "..."}.', f"improved={improved} before={m1} after={m2} edges={edges} degrees={deg} circuit={g2}")
        t = r["why"]; fc = faithful(t, {"swaps": {m1["swaps"], m2["swaps"], levers["placement_swaps"]}, "cx": {m1["cx"], m2["cx"], levers["placement"]}}, edges, n)
        if fc["passed"]: why = t
        else: stats["unfaithful_blocked"] = fc["mismatches"]
    except Exception: pass
    stats.pop("_rejections", None)
    yield {"stage": "refine", "source": src2, "gates": g2, "why": why, "before": m1, "after": m2, "stats": stats,
           "improved": improved, "levers": levers}
