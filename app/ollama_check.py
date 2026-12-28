"""Startup prerequisite check; no model generation or cloud calls."""
import sys
import httpx
from app.config import settings
def main():
    try:
        with httpx.Client(trust_env=False,timeout=5,follow_redirects=False) as client:
            response=client.get("http://127.0.0.1:11434/api/tags")
            response.raise_for_status()
            models=[m.get("name") for m in response.json().get("models",[])]
        if settings.ollama_model not in models: raise ValueError("Model not installed: "+settings.ollama_model)
        print("Local Ollama model available: "+settings.ollama_model)
        if "--probe" in sys.argv:
            from app.modelclient import call,Budget
            from app.models import ConnectionProbe
            print("Testing structured response through Microsoft Agent Framework...",flush=True)
            result=call("You are a connection probe. Return JSON with ready=true.",{"ping":"ready"},ConnectionProbe,Budget(10000),lambda p:None,512)
            if not result.ready: raise RuntimeError("Connection probe did not report ready")
            print("Agent Framework -> local Ollama: READY",flush=True)
    except Exception as exc:
        print("Ollama not ready: "+str(exc),file=sys.stderr)
        print("Start Ollama and run: ollama pull "+settings.ollama_model,file=sys.stderr)
        sys.exit(1)
if __name__=="__main__": main()
