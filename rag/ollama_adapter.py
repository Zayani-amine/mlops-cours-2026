#!/usr/bin/env python3
"""Minimal local LLM server exposing the Ollama API and an OpenAI-compatible endpoint.

Uses a real local GGUF model (Qwen2.5-0.5B-Instruct) through llama-cpp-python.
Documented workaround: the official Ollama binary/image could not be downloaded on this host.
"""
import json
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from llama_cpp import Llama

MODEL = "qwen2.5:0.5b"
GGUF = Path("/home/zayani/.cache/qwen2.5-0.5b-q4.gguf")
llm = Llama(model_path=str(GGUF), n_ctx=8192, n_threads=4, verbose=False)
app = FastAPI(title="Local Ollama-compatible LLM", version="0.35.1")


@app.get("/")
def root():
    return {"status": "ok", "model": MODEL, "engine": "llama-cpp-python"}


@app.get("/api/version")
def version():
    return {"version": "0.35.1"}


@app.get("/api/tags")
def tags():
    return {"models": [{
        "name": MODEL,
        "model": MODEL,
        "modified_at": "2026-12-21T00:00:00Z",
        "size": GGUF.stat().st_size,
        "digest": "sha256:local-qwen25-05b",
        "details": {"format": "gguf", "family": "qwen2", "parameter_size": "0.5B",
                    "quantization_level": "Q4_K_M"},
    }]}


@app.post("/api/chat")
async def chat(request: Request):
    body = await request.json()
    messages = body.get("messages", [])
    options = body.get("options") or {}
    max_tokens = int(body.get("num_predict") or options.get("num_predict") or 512)
    temperature = float(options.get("temperature", 0.1))
    kwargs = {"max_tokens": max_tokens, "temperature": temperature}
    if body.get("format") in ("json", "json_object"):
        kwargs["response_format"] = {"type": "json_object"}
    out = llm.create_chat_completion(messages=messages, **kwargs)
    text = out["choices"][0]["message"].get("content", "")
    usage = out.get("usage", {})
    return {
        "model": MODEL,
        "created_at": "2026-12-21T00:00:00Z",
        "message": {"role": "assistant", "content": text},
        "done": True,
        "done_reason": "stop",
        "prompt_eval_count": usage.get("prompt_tokens", 0),
        "eval_count": usage.get("completion_tokens", 0),
    }


@app.post("/v1/chat/completions")
async def openai_chat(request: Request):
    body = await request.json()
    messages = body.get("messages", [])
    kwargs = {"max_tokens": int(body.get("max_tokens") or 2048),
              "temperature": float(body.get("temperature", 0))}
    if body.get("response_format"):
        kwargs["response_format"] = body["response_format"]
    out = llm.create_chat_completion(messages=messages, **kwargs)
    choice = out["choices"][0]
    usage = out.get("usage", {})
    return {
        "id": "chatcmpl-local",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": body.get("model", MODEL),
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": choice["message"].get("content", "")},
            "finish_reason": choice.get("finish_reason", "stop"),
        }],
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        },
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=11434, log_level="info")
