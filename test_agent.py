"""Agent self-checks with a scripted fake LLM. Run: python test_agent.py"""
import llm, agent, engine as E

def run_with(fake, prompt="3-qubit GHZ", topo="linear"):
    llm.call_llm = fake
    return list(agent.run(E.parse_prompt(prompt, topo)))

def down(s, u): raise RuntimeError("API down: 404")

# A. LLM outage is NOT a verifier catch, and falls back honestly
last = run_with(down)[-1]
assert last["stats"]["caught"] == 0 and "llm_error" in last["stats"] and last["source"] == "fallback"

# B. An invalid proposal IS a catch, shown as a rejected event, then repaired
calls = {"n": 0}
def wrong_then_right(system, user):
    calls["n"] += 1
    if "NOTHING about hardware" in system: return {"gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [0, 2]}]}
    if "FEWER" in system: return {"gates": [{"g": "h", "q": [0]}]} if calls["n"] == 2 else {"gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [1, 2]}]}
    return {"why": "It removes 7 SWAPs and uses 9 CNOTs on edge (0, 2)."}   # hallucinated numbers and a non-edge
evs = run_with(wrong_then_right); last = evs[-1]
assert any("rejected" in e for e in evs), "rejected proposal must be visible"
assert last["stats"]["caught"] >= 1 and last["improved"] and last["source"] == "llm"
assert "7 SWAPs" not in last["why"] and "unfaithful_blocked" in last["stats"], "hallucinated explanation must be blocked"

# C. A valid-but-not-cheaper proposal is tracked separately, never as a verifier catch
def valid_not_cheaper(system, user):
    if "NOTHING about hardware" in system: return {"gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [0, 2]}]}
    if "FEWER" in system: return {"gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [0, 2]}]}
    raise RuntimeError("no explanation")
last = run_with(valid_not_cheaper)[-1]
assert last["stats"]["caught"] == 0 and last["stats"].get("not_better", 0) >= 1

# D. Toffoli: honest outcome, no fake improvement
last = run_with(down, "Toffoli", "linear")[-1]
assert last["improved"] is False and last["before"]["cx"] >= 6
print("ALL AGENT CHECKS PASSED")
