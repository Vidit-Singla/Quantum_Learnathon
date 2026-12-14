# LoopLens: an AI agent that shows you why a quantum circuit is expensive, and checks its own work

**Subtitle:** A verifier-gated agentic tutor for hardware-aware quantum circuit compilation (Track 08: Agentic AI in Quantum Computing)

**Try it:** [LIVE APP URL] · **Code:** https://github.com/vashita-pandey/LoopLens · **Video (optional):** [VIDEO URL]

## The problem

A quantum circuit that is *logically* correct can still be *physically* expensive. Real chips connect only some qubit pairs, so the compiler inserts SWAP gates to move states around. Each SWAP costs three CNOTs, and CNOTs are the noisiest operation on today's devices. Textbooks draw idealised circuits and the transpiler hides its work, so learners never see this cost.

## What LoopLens does

You type a task ("Prepare a 4-qubit GHZ state on a ring", "Apply a CNOT with control q0 and target q4", "Toffoli") and pick a hardware topology. An agent then runs the loop the track asks for, and every stage is animated:

**Plan → Generate → Verify → Analyze → Refine**

1. The LLM writes the *textbook* circuit, deliberately told nothing about the hardware.
2. Qiskit verifies it and routes it onto the coupling map. You see the inserted SWAPs in red, on the circuit and on the hardware graph.
3. The agent rewrites the circuit. The rewrite is accepted only if it is verified correct **and** cheaper in physical CNOTs.
4. A side-by-side counterfactual shows exactly what changed, in SWAPs, CNOTs, depth and noisy fidelity.

5. **Built-in simulation (noise lab):** a slider sets the error of every two-qubit gate and both circuits are re-run on a noisy quantum simulator in real time. Learners see a fidelity-vs-noise curve and ideal-vs-noisy measurement histograms, so they can *find out for themselves* why removing SWAPs matters more as hardware gets noisier.

Supported: GHZ, Bell pair, CNOT, Toffoli on 3 to 6 qubits; linear, ring, T-shaped, star and all-to-all hardware.

## Why you can trust the agent

- **The LLM only proposes.** It returns gates as JSON, never code, and nothing it writes is executed.
- **Qiskit is the only source of truth.** State tasks are checked by statevector fidelity, gate tasks by unitary equivalence. A wrong proposal is rejected on screen and repaired.
- **Explanations are fact-checked.** Every SWAP or CNOT count, coupling edge and qubit index quoted in the agent's explanation must match Qiskit's record, or the text is replaced by a grounded one.
- **Honest counting.** A SWAP is always priced as 3 CNOTs; a Toffoli is priced as its real decomposition. A "verifier catch" means a wrong circuit only, never an API error.

## What we found: two levers, not one

Fewer SWAPs is not automatically cheaper. For each case LoopLens compares three costs, in physical CNOTs:
the textbook circuit routed naively; **Qiskit's own best effort** (plain `transpile()`, free qubit layout, optimization level 3); and the agent's restructured circuit.

| Task, hardware | Textbook | Qiskit best | Restructured | Cheapest |
|---|---|---|---|---|
| GHZ-3, line | 5 | 2 | 2 | Qiskit's optimizer |
| GHZ-4, ring | 6 | 6 | **3** | restructuring |
| GHZ-5, line | 13 | 10 | **4** | restructuring |
| Bell pair q0,q3, line | 7 | **1** | 8 | Qiskit's optimizer |
| CNOT q0→q4, line | 10 | **1** | 12 | Qiskit's optimizer |
| Toffoli, line | 15 | **9** | 15 | Qiskit's optimizer |

Across 15 task and topology cases, restructuring is the cheapest lever in 5 (the larger GHZ states, where no qubit layout can avoid the SWAPs) and Qiskit's own optimizer is cheapest in 10 (two-qubit interactions, where simply placing the qubits next to each other fixes it). In the Bell and CNOT cases the SWAP-free rewrite has *more* CNOTs than SWAP routing, so LoopLens marks it **"no improvement"** instead of claiming a win. The app tells the learner which lever applies and why.

## How it meets the Track 08 brief

- Agentic loop visualised stage by stage: yes.
- LLM agent taking a natural-language prompt: yes, typed prompts are parsed into tasks.
- SWAP insertion on a coupling map and CNOT reduction shown visually: yes (circuit view, hardware graph, comparison table).
- Simulation built into the website: yes (the noise lab runs Qiskit Aer behind the page).
- Works without internet or an API key: yes, via recorded agent runs, clearly labelled as recordings.

## Limitations (stated plainly)

- Noisy fidelity comes from a simulated depolarizing model (2% per two-qubit gate), not a real device.
- Supports 3 to 6 qubits and four task families; Toffoli has no known SWAP-free rewrite, and the app says so.
- The learning claim (does watching the agent's counterfactual help students predict SWAP cost?) is a hypothesis we have not yet tested with learners.

## Team

[TEAM NAME]: Vashita Pandey, [TEAMMATE NAMES]. Stack: Python, Qiskit and Qiskit Aer, FastAPI, plain HTML/SVG front end, Gemini through an OpenAI-compatible adapter.
