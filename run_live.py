"""Run the agent from the command line (uses your LLM env vars if set, else the labelled fallback).
Usage: python run_live.py "Prepare a 4-qubit GHZ state" t_shape"""
import sys, time
import agent, engine
prompt = sys.argv[1] if len(sys.argv) > 1 else "Prepare a 4-qubit GHZ state"
topo = sys.argv[2] if len(sys.argv) > 2 else "t_shape"
spec = engine.parse_prompt(prompt, topo)
t0 = time.time()
for ev in agent.run(spec, prompt):
    s = ev["stage"]
    if s == "plan": print(f"PLAN     {ev['goal']}  hardware={ev['topology']} edges={ev['edges']}")
    elif s == "generate": print(f"GENERATE source={ev['source']:8s} gates={ev['gates']}")
    elif s == "verify": print(f"VERIFY   pass{ev['pass']} " + (f"passed={ev['verifier']['passed']} F={ev['verifier']['fidelity']}" if "rejected" not in ev else f"REJECTED proposal caught: {ev['rejected']}"))
    elif s == "analyze": print(f"ANALYZE  pass{ev['pass']} {ev['metrics']}")
    elif s == "refine":
        print(f"REFINE   source={ev['source']:8s} improved={ev['improved']} gates={ev['gates']}")
        print(f"WHY      {ev['why']}")
        if ev["levers"]: print(f"LEVERS   {ev['levers']['lever']}: textbook {ev['levers']['trivial']} CNOTs, Qiskit best {ev['levers']['placement']}, restructured {ev['levers']['restructured']}")
        print(f"STATS    {ev['stats']}")
print(f"total {time.time()-t0:.1f}s")
