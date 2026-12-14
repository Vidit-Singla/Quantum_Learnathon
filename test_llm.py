import os, time, llm
print("model:", os.environ.get("LLM_MODEL"))
t = time.time()
r = llm.call_llm("Reply with a JSON object with key ok set to true and key gates set to a list containing one gate h on qubit 0, written as {\"g\":\"h\",\"q\":[0]}.", "ping")
print("reply:", r)
print(f"latency: {time.time()-t:.1f}s")
