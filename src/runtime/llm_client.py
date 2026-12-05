import time

from openai import AsyncOpenAI
from pydantic import BaseModel


class LLMResponse(BaseModel):
    content: str
    ttft_ms: float
    tpot_ms: float
    total_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

class LLMClient:
    def __init__(self, model: str, api_key: str | None = None, base_url: str | None = None) -> None:
        self.model = model
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    async def chat(self, messages: list[dict[str, str]], temperature: float = 0.0) -> LLMResponse:
        t_start = time.perf_counter()
        t_first: float | None = None
        chunks: list[str] = []
        prompt_tokens = 0
        completion_tokens = 0
        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            stream=True,
            stream_options={"include_usage": True},
            response_format={"type":"json_object"},
        )
        async for chunk in stream:
            if (chunk.choices):
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    if t_first is None:
                        t_first = time.perf_counter()
                    chunks.append(delta)
            if getattr(chunk, "usage", None):
                prompt_tokens = chunk.usage.prompt_tokens or 0
                completion_tokens = chunk.usage.completion_tokens or 0
        t_end = time.perf_counter()
        total_ms = (t_end - t_start) * 1000
        ttft_ms = (t_first - t_start) * 1000 if t_first is not None else total_ms
        tpot_ms = ((t_end - t_first) * 1000 / (completion_tokens - 1)) if (t_first is not None and completion_tokens > 1) else 0.0
        total_tokens = prompt_tokens + completion_tokens

        return LLMResponse(content="".join(chunks),
                           ttft_ms=ttft_ms,
                           tpot_ms=tpot_ms,
                           total_ms=total_ms,
                           prompt_tokens=prompt_tokens,
                           completion_tokens=completion_tokens,
                           total_tokens=total_tokens,
                           )
                    
