---
title: LoopLens
short_description: Verifier-gated agent that teaches hardware-aware quantum circuit compilation
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

<div align="center">

# 🔍 LoopLens

**An explainable, verifier-gated AI agent that shows you why a quantum circuit is expensive, and checks its own work.**

*Quantum Learn-A-Thon 2026 · Track 08: Agentic AI in Quantum Computing*

<br>

<a href="https://looplens-foo3.onrender.com/"><img src="https://img.shields.io/badge/%F0%9F%8C%90%20LIVE%20WEBSITE-Try%20LoopLens%20now-6929c4?style=for-the-badge&labelColor=3b1d7a" alt="Live website" height="48"></a>
&nbsp;
<a href="https://youtu.be/3erjdpb5Q6E"><img src="https://img.shields.io/badge/%E2%96%B6%20DEMO%20VIDEO-Watch%20on%20YouTube-ff0000?style=for-the-badge&labelColor=7a0000" alt="Demo video" height="48"></a>

<br><br>

<a href="https://youtu.be/3erjdpb5Q6E"><img src="https://img.youtube.com/vi/3erjdpb5Q6E/maxresdefault.jpg" alt="Watch the LoopLens demo video" width="560"></a>

*Click the image to watch the demo*

<br>

| 🌐 Live website | 🎬 Demo video | 💻 Source code |
|:---:|:---:|:---:|
| **[looplens-foo3.onrender.com](https://looplens-foo3.onrender.com/)** | **[youtu.be/3erjdpb5Q6E](https://youtu.be/3erjdpb5Q6E)** | **[GitHub](https://github.com/Vidit-Singla/Quantum_Learnathon)** |

</div>

> The live site runs on a free tier and may take up to a minute to wake up on the first visit.

---

## The problem

A quantum circuit that is logically correct can still be physically expensive. Real chips connect only some pairs of qubits, so the compiler inserts **SWAP gates**. Each SWAP costs **three CNOTs**, and CNOTs are the noisiest operation on today's devices. Textbooks draw idealised circuits and the transpiler hides its work, so learners rarely see this cost.

## What LoopLens does

Type or pick a request such as *"Prepare a 4-qubit GHZ state"*, choose a hardware topology, and watch the agent run:

```
Plan → Generate → Verify → Analyze → Refine
```

1. The LLM writes the textbook circuit, told nothing about the hardware.
2. Qiskit verifies it and routes it onto the coupling map. Inserted SWAPs show in red.
3. The agent proposes a restructured circuit, accepted only if it is verified correct **and** cheaper in physical CNOTs.
4. A before/after comparison shows SWAPs, CNOTs, depth and noisy fidelity.
5. A **noise lab** slider re-runs both circuits on a noisy simulator, giving a fidelity-vs-noise curve and measurement histograms.

**Supports:** GHZ, Bell pair, distant CNOT and Toffoli, on 3 to 6 qubits, over linear, ring, T-shaped, star or all-to-all hardware.

## Why you can trust the agent

- **The LLM only proposes.** It returns JSON gate lists, never code, and nothing it writes is executed.
- **Qiskit is the source of truth.** Wrong proposals are rejected on screen and repaired.
- **Explanations are fact-checked.** Every SWAP/CNOT count, edge and qubit quoted must match Qiskit's record.
- **Honest counting.** A SWAP is 3 CNOTs, a Toffoli is its real decomposition, and a "verifier catch" means a wrong circuit only.
- **Honest labels.** Each circuit is badged **LLM**, **rule-based fallback** or **recorded**.

## Key finding: two levers, not one

Fewer SWAPs is not always cheaper. LoopLens compares the textbook circuit, Qiskit's best effort (`transpile()`, free layout, optimization level 3) and the agent's restructured circuit, in physical CNOTs.

| Task, hardware | Textbook | Qiskit best | Restructured | Cheapest |
|---|---:|---:|---:|---|
| GHZ-4, ring | 6 | 6 | **3** | Restructuring |
| GHZ-5, line | 13 | 10 | **4** | Restructuring |
| Bell pair q0,q3, line | 7 | **1** | 8 | Qiskit's optimizer |
| CNOT q0→q4, line | 10 | **1** | 12 | Qiskit's optimizer |
| Toffoli, line | 15 | **9** | 15 | Qiskit's optimizer |

Across 15 cases, restructuring wins 5 (larger GHZ states) and Qiskit's optimizer wins 10 (two-qubit interactions). When a rewrite is not cheaper, the app says **"no improvement"**.

---

## Run it locally

Requires **Python 3.10+** and **Git**. No API key is needed for Replay mode.

```bash
git clone https://github.com/Vidit-Singla/Quantum_Learnathon.git
cd Quantum_Learnathon
python -m pip install -r requirements.txt
python -m uvicorn server:app --port 8000
```

Open **http://localhost:8000**, pick a preset, keep **Replay** mode and press **Run agent**.

**Docker:**

```bash
docker build -t looplens .
docker run -p 7860:7860 looplens
```

### Optional: Live mode

Any OpenAI-compatible provider works (we use Google Gemini's free tier). Set these in the terminal you start the server from, and never commit your key.

```bash
export LLM_API_KEY=your_key_here
export LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
export LLM_MODEL=gemini-3.5-flash-lite
```

On Windows PowerShell use `$env:LLM_API_KEY="..."` and so on. Check with `python test_llm.py`, then switch the site to **Live**. Without a key, Live mode uses the labelled rule-based fallback.

## Project layout

| File | Purpose |
|---|---|
| `engine.py` | Qiskit engine: coupling maps, verifier, routing, SWAP/CNOT counts, noisy simulation |
| `agent.py` | The five-stage agent loop with verification and repair |
| `llm.py` | Provider-agnostic LLM adapter |
| `server.py` | FastAPI server streaming stages to the browser |
| `static/index.html` | Front end |
| `replay/` | Recorded runs for offline mode (re-record with `make_replay.py`) |
| `eval_suite.py`, `eval_faithfulness.py` | Evaluation table (`results.csv`) and explanation fact-check |
| `test_engine.py`, `test_agent.py` | Self-checks, each ends with `ALL ... CHECKS PASSED` |

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named 'qiskit'` | Reinstall with `python -m pip install -r requirements.txt` and start with `python -m uvicorn ...` |
| Port 8000 in use | Use `--port 8001` |
| "Run agent" errors | Start the server from inside the `Quantum_Learnathon` folder |
| Live mode shows "RULE-BASED FALLBACK" | Variables not set in that terminal, or the call failed. Run `python test_llm.py` |
| LLM returns 404 | Wrong model name. Run `python probe_models.py` |

## Limitations

- Fidelity comes from a simulated depolarizing noise model (2% per two-qubit gate), not real hardware.
- Four task families on 3 to 6 qubits. Toffoli has no known SWAP-free rewrite.
- The learning benefit for students is a hypothesis we have not yet tested.

## Team Quantastic

Vashita Pandey · Vidit Singla · Anand Mehrotra

Built with Python, Qiskit and Qiskit Aer, FastAPI, a plain HTML/SVG front end, and Gemini through an OpenAI-compatible adapter.
