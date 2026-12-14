import os, time
from openai import OpenAI
c = OpenAI(api_key=os.environ["LLM_API_KEY"], base_url=os.environ.get("LLM_BASE_URL"), timeout=25, max_retries=0)
print("base_url:", os.environ.get("LLM_BASE_URL"))
for m in ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite"]:
    t = time.time()
    try:
        r = c.chat.completions.create(model=m, max_tokens=20, messages=[{"role": "user", "content": "say ok"}])
        print(f"OK    {m:28s} {time.time()-t:4.1f}s  {r.choices[0].message.content!r}")
    except Exception as e:
        print(f"FAIL  {m:28s} {time.time()-t:4.1f}s  {type(e).__name__}: {str(e)[:90]}")
