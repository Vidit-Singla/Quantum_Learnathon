---
title: LoopLens
short_description: Verifier-gated agent that teaches hardware-aware quantum circuit compilation
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# LoopLens

An explainable, verifier-gated agent that teaches hardware-aware quantum circuit compilation.
Quantum Learn-A-Thon 2026, Track 08 (Agentic AI in Quantum Computing).

**What it does:** you type (or pick) a request such as "Prepare a 4-qubit GHZ state on a ring of qubits". Supported tasks:
GHZ states, Bell pairs, CNOT between distant qubits, and Toffoli, on 3 to 6 qubits and on linear, ring, T-shaped, star
or all-to-all hardware. An agent runs
Plan, Generate, Verify, Analyze, Refine. You watch it write a textbook circuit, see the SWAP gates the hardware forces,
and see a restructured circuit that removes them. The LLM only proposes circuits as JSON gate lists (it never writes code).
Qiskit verifies every proposal and is the only source of truth for SWAP and CNOT counts.

---

## Run the website on your computer

You need: **Python 3.10 or newer** and **Git**. No API key is needed for the default Replay mode.

### Step 1. Check Python and Git are installed

Open a terminal (Windows: press the Windows key, type `cmd`, press Enter) and run:

```
python --version
git --version
```

Both must print a version. If `python` is not recognised, install Python from https://www.python.org/downloads/
and tick **"Add python.exe to PATH"** during install, then open a new terminal.
If `git` is not recognised, install it from https://git-scm.com/downloads then open a new terminal.

> On Mac or Linux use `python3` instead of `python` in every command below.

### Step 2. Download the project

```
git clone https://github.com/vashita-pandey/LoopLens.git
```
```
cd LoopLens
```

### Step 3. Install the libraries (one time, takes a few minutes)

```
python -m pip install -r requirements.txt
```

Use exactly `python -m pip` (not just `pip`) so the libraries go into the same Python you will run the server with.

### Step 4. Start the server

```
python -m uvicorn server:app --port 8000
```

Wait until you see `Uvicorn running on http://127.0.0.1:8000`. Leave this terminal window open.

### Step 5. Open the website

Open a browser and go to:

**http://localhost:8000**

### Step 6. Use it

1. Pick a preset from the dropdown (for example "GHZ-4 on a ring").
2. Leave the mode on **Replay** (works offline, no key needed).
3. Press **Run agent** and watch the five stages light up.

To stop the server, click its terminal window and press `Ctrl+C`.

---

## What you should see

- The five-stage loop highlights one stage at a time.
- **Pass 1:** the textbook circuit routed onto the hardware, with any inserted SWAP gates in red.
- **Pass 2:** the restructured circuit, with fewer SWAPs and fewer CNOTs.
- **Coupling map:** the hardware graph, with SWAP edges in red and edges used by the refined circuit in green.
- **Two levers:** compares the textbook circuit, Qiskit's own best effort (plain `transpile()` with a free layout at
  optimization level 3) and the agent's restructured circuit, all in physical CNOTs. Sometimes restructuring wins,
  sometimes Qiskit's optimizer already wins, and sometimes SWAP routing is already the cheapest option. The app says which.
- If the agent's rewrite is not cheaper, the circuit is marked **no improvement**. Fewer SWAPs is not always cheaper.
- **Noise lab (built-in simulation):** drag a slider to change the error of every two-qubit gate and watch both circuits
  re-run on a noisy quantum simulator: a fidelity-vs-noise curve and ideal-vs-noisy measurement histograms.
- A before/after table. Fidelity numbers come from a *simulated* noise model, not a real device.

The badge on each circuit says whether it came from the **LLM** or the **rule-based fallback**, and whether it is a
**recorded** replay.

---

## Optional: Live mode with a real LLM

Live mode calls an LLM. Any OpenAI-compatible provider works. We use Google Gemini's free tier.

1. Create a free key at https://aistudio.google.com/apikey
2. In the **same terminal** you will start the server from, set three variables.
   **Never put the key in a file or commit it. This repository is public.**

   Windows (Command Prompt):
   ```
   set LLM_API_KEY=paste_your_key_here
   set LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   set LLM_MODEL=gemini-3.5-flash-lite
   ```
   Windows (PowerShell):
   ```
   $env:LLM_API_KEY="paste_your_key_here"
   $env:LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai/"
   $env:LLM_MODEL="gemini-3.5-flash-lite"
   ```
   Mac / Linux:
   ```
   export LLM_API_KEY=paste_your_key_here
   export LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   export LLM_MODEL=gemini-3.5-flash-lite
   ```
3. Check the connection: `python test_llm.py` (should print a reply and a latency of a few seconds).
4. Start the server (Step 4), switch the website to **Live**, and press **Run agent**.
5. To re-record the offline replays with the real LLM: `python make_replay.py`

These variables only last for that terminal window. If you close it, set them again.
Without a key, Live mode still works but uses the rule-based fallback and labels it as such.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognised | Reinstall Python and tick "Add python.exe to PATH", then open a new terminal. |
| `ModuleNotFoundError: No module named 'qiskit'` | You installed into a different Python. Run `python -m pip install -r requirements.txt` again, then start the server with `python -m uvicorn ...`. Avoid the `py` launcher, it may pick a different Python. |
| Port 8000 is already in use | Use another port: `python -m uvicorn server:app --port 8001` and open http://localhost:8001 |
| Page loads but "Run agent" shows an error | Make sure you started the server from inside the `LoopLens` folder (Step 2 `cd LoopLens`). |
| Live mode shows "RULE-BASED FALLBACK" | The key or model variables are not set in that terminal, or the call failed. Run `python test_llm.py` to see the exact error. |
| Error 404 from the LLM | The model name is wrong or retired. List your models: `python probe_models.py`, or check the provider's model page, then change `LLM_MODEL`. |
| Request timed out | That model is slow or rate-limited. Try `gemini-3.1-flash-lite`, or use Replay mode. |

Quick self-tests without the website (each should end with `ALL ... CHECKS PASSED`):
`python test_engine.py` and `python test_agent.py`.

## Evaluation

- `python eval_suite.py` prints a table of 15 task and topology cases (textbook cost, Qiskit's own best effort,
  restructured circuit, cheapest lever) and writes `results.csv`.
- `python eval_faithfulness.py` verifies the explanations in `replay/` against Qiskit's ground truth.

Counting rules: a **verifier catch** is only an invalid or wrong circuit. API failures and valid-but-not-cheaper proposals
are tracked separately. A SWAP is always priced as 3 CNOTs, and a Toffoli is priced as its real decomposition.

---

## Project layout

| File | Purpose |
|---|---|
| `engine.py` | Quantum engine: coupling maps, verifier gate, routing, SWAP and CNOT counts, noisy fidelity, placement-vs-restructure analysis |
| `agent.py` | The five-stage agent loop; LLM proposals are checked by the verifier before use |
| `llm.py` | Provider-agnostic LLM adapter (OpenAI-compatible) |
| `server.py` | FastAPI server that streams the agent's stages to the browser |
| `static/index.html` | The website (plain HTML, CSS and JS, no internet needed) |
| `replay/` | Recorded agent runs used by Replay mode |
| `make_replay.py` | Re-record the replays |
| `test_engine.py`, `test_agent.py` | Self-checks (engine correctness; agent verifier, repair and honesty rules) |
| `eval_suite.py` | Evaluation table across tasks and topologies (no LLM needed). Writes `results.csv` |
| `eval_faithfulness.py` | Checks every number, edge and qubit quoted in the explanations against Qiskit's record |
| `test_llm.py`, `run_live.py`, `probe_models.py` | LLM connection test, command-line agent run, model-name check |

Noisy fidelity comes from a simulated depolarizing noise model (2% error per two-qubit gate), not real hardware.
