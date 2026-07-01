import os
import json
import urllib.request
import urllib.error

OLLAMA_ENDPOINT = os.getenv("OLLAMA_ENDPOINT", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "30"))

def is_ollama_available() -> bool:
    try:
        req = urllib.request.Request(f"{OLLAMA_ENDPOINT}/api/tags")
        with urllib.request.urlopen(req, timeout=1.0) as response:
            return response.status == 200
    except Exception:
        return False

def call_ollama(prompt: str, system_prompt: str = "", json_format: bool = False, model: str = None, temperature: float = 0.0) -> str:
    url = f"{OLLAMA_ENDPOINT}/api/generate"
    
    final_model = OLLAMA_MODEL
    if model:
        if "." in model:
            final_model = model.split(".")[-1]
        else:
            final_model = model

    payload = {
        "model": final_model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature
        }
    }
    if system_prompt:
        payload["system"] = system_prompt
    if json_format:
        payload["format"] = "json"
        
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"}
    )
    try:
        # Give LLM a configurable timeout (default 30 seconds) to generate output locally
        with urllib.request.urlopen(req, timeout=OLLAMA_TIMEOUT) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            return res_data.get("response", "")
    except urllib.error.URLError as e:
        print(f"[LLM] Ollama connection error: {e}")
        return ""
    except Exception as e:
        print(f"[LLM] Ollama error: {e}")
        return ""
