"""LoopLens server. /api/run streams the agent loop as Server-Sent Events.
mode=live   -> real agent (LLM if LLM_API_KEY is set, else labelled rule-based fallback)
mode=replay -> recorded run from replay/<key>.json (works offline); if none exists for a typed prompt, runs live."""
import json, time, os
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse
import agent, engine

app = FastAPI()
PRESETS = [
    {"id": "ghz3_line", "label": "GHZ-3 on a line", "topology": "linear", "prompt": "Create a 3-qubit GHZ state"},
    {"id": "ghz4_t", "label": "GHZ-4 on a T-shaped map", "topology": "t_shape", "prompt": "Prepare a 4-qubit GHZ state"},
    {"id": "ghz4_ring", "label": "GHZ-4 on a ring", "topology": "ring", "prompt": "Prepare a 4-qubit GHZ state"},
    {"id": "ghz5_line", "label": "GHZ-5 on a line", "topology": "linear", "prompt": "Prepare a 5-qubit GHZ state"},
    {"id": "bell_far", "label": "Bell pair on distant qubits", "topology": "linear", "prompt": "Prepare a Bell pair on q0 and q3"},
    {"id": "cnot_far", "label": "CNOT q0 to q4 on a line", "topology": "linear", "prompt": "Apply a CNOT with control q0 and target q4"},
    {"id": "toffoli", "label": "Toffoli on a line", "topology": "linear", "prompt": "Apply a Toffoli with controls q0, q1 and target q2"},
]

def sse(ev): return f"data: {json.dumps(ev)}\n\n"

def stream(prompt, topology, mode):
    try:
        spec = engine.parse_prompt(prompt, topology)
    except ValueError as e:
        yield sse({"stage": "error", "msg": str(e)}); return
    path = f"replay/{spec['key']}.json"
    if mode == "replay" and os.path.exists(path):
        for ev in json.load(open(path)):
            ev["replayed"] = True; yield sse(ev); time.sleep(0.9)
        return
    if mode == "replay":
        yield sse({"stage": "notice", "msg": "No recording for this prompt, so it runs live (the LLM is used only if configured)."})
    try:
        for ev in agent.run(spec, prompt):
            ev["replayed"] = False; yield sse(ev)
    except Exception as e:
        yield sse({"stage": "error", "msg": f"{type(e).__name__}: {e}"})

@app.get("/api/presets")
def presets(): return JSONResponse(PRESETS)

@app.get("/api/topologies")
def topologies(): return JSONResponse(list(engine.TOPOLOGIES))

@app.get("/api/status")
def status():
    return {"llm_configured": bool(os.environ.get("LLM_API_KEY")), "model": os.environ.get("LLM_MODEL"),
            "replays": sorted(f for f in os.listdir("replay") if f.endswith(".json"))}

@app.get("/api/run")
def run(prompt: str = "", topology: str = "linear", mode: str = "replay"):
    return StreamingResponse(stream(prompt, topology, mode), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

@app.post("/api/simulate")
async def simulate(req: Request):
    try:
        d = await req.json()
        spec = engine.parse_prompt(d.get("prompt", ""), d.get("topology", "linear"))
        p2 = min(max(float(d.get("p2", 0.02)), 0.0), 0.2)
        return JSONResponse(engine.simulate_lab(spec, [d["ops1"], d["ops2"]], p2))
    except Exception as e:
        return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=400)

@app.get("/")
def index(): return FileResponse("static/index.html")
