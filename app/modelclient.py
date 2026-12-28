"""Agent Framework adapter for OpenAI or the local Ollama server. Offline mode never calls this adapter."""
import asyncio,json,time
from app.config import settings
class BudgetExceeded(RuntimeError): pass
class Budget:
    def __init__(self,limit=None): self.limit=limit if limit is not None else settings.run_token_budget; self.used=0
    def reserve(self,prompt,max_output=2500):
        # UTF-8 byte count is a conservative input token proxy; reserve output before each attempt.
        n=len(prompt.encode())+max_output
        if self.used+n>self.limit: raise BudgetExceeded("run token budget exhausted")
        self.used+=n
        return n
async def _request(instructions,prompt,schema,max_output):
    from agent_framework import Agent
    from agent_framework.openai import OpenAIChatClient, OpenAIChatCompletionClient
    from openai import AsyncOpenAI
    import httpx
    local=settings.model_mode=="ollama"
    if not local and (not settings.openai_api_key or settings.openai_api_key.startswith("replace-")):
        raise RuntimeError("OPENAI_API_KEY not configured")
    # Never send local document contents or keys outside loopback in Ollama mode.
    kwargs={"api_key":"ollama" if local else settings.openai_api_key,"max_retries":0,"timeout":settings.model_timeout_seconds}
    if local:
        kwargs.update(base_url="http://127.0.0.1:11434/v1",http_client=httpx.AsyncClient(trust_env=False,timeout=settings.model_timeout_seconds,follow_redirects=False))
    async with AsyncOpenAI(**kwargs) as client:
        name={"Classification":"DocumentScreeningAgent","FrameworkExtract":"FrameworkExtractor","ModelFinding":"EvidenceAssessor","ValidationFinding":"FindingsValidator","ConnectionProbe":"ConnectionProbe"}.get(schema.__name__,"EvidenceCompiler")
        provider=(OpenAIChatCompletionClient(model=settings.ollama_model,async_client=client) if local else OpenAIChatClient(model=settings.openai_model,async_client=client))
        agent=Agent(client=provider,name=name,instructions=instructions)
        # Qwen3 supports /no_think. Structured output is enforced with a schema.
        result=await agent.run(prompt+("\n/no_think" if local else ""),options={"response_format":schema,"max_tokens":max_output,"temperature":0,**({"reasoning_effort":"none"} if local else {})})
        value=getattr(result,"value",None)
        return value if isinstance(value,schema) else schema.model_validate_json(result.text)

def call(instructions,payload,schema,budget,log,max_output=2500):
    prompt=json.dumps(payload,ensure_ascii=False)
    if settings.model_mode=="ollama":
        prompt+="\nReturn JSON matching this schema: "+json.dumps(schema.model_json_schema(),ensure_ascii=False)
        if len((instructions+prompt).encode())>24000: raise ValueError("local prompt exceeds the supported input size; split the document")
    for i in range(settings.max_retries+1):
        reserved=budget.reserve(instructions+prompt,max_output)
        try:
            result=asyncio.run(asyncio.wait_for(_request(instructions,prompt,schema,max_output),settings.model_timeout_seconds))
            log({"attempt":i+1,"status":"ok","reserved_tokens_upper_estimate":reserved,"provider":settings.model_mode})
            return result
        except Exception as e:
            log({"attempt":i+1,"status":"failed","error_type":type(e).__name__,"reserved_tokens_upper_estimate":reserved,"provider":settings.model_mode})
            if i==settings.max_retries: raise
            time.sleep(2**i)
