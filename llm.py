"""Provider-agnostic LLM adapter (OpenAI-compatible protocol).
Set LLM_API_KEY, LLM_BASE_URL, LLM_MODEL. No key -> NoLLM -> rule-based fallback."""
import os, json, re

class NoLLM(Exception):
    pass

def call_llm(system: str, user: str) -> dict:
    key = os.environ.get("LLM_API_KEY")
    if not key:
        raise NoLLM("LLM_API_KEY not set")
    from openai import OpenAI
    client = OpenAI(api_key=key, base_url=os.environ.get("LLM_BASE_URL"), timeout=20)
    r = client.chat.completions.create(
        model=os.environ["LLM_MODEL"], temperature=0.2,
        messages=[{"role": "system", "content": system + "\nReply with ONLY a JSON object."},
                  {"role": "user", "content": user}])
    txt = r.choices[0].message.content
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0))
