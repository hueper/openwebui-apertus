"""
Minimal OpenAI-compatible adapter for the Apertus SageMaker endpoint.

LiteLLM's sagemaker streaming handler has a bug where it receives the
generated_text but emits only the finish chunk with empty delta content.
This adapter sits between LiteLLM (openai provider) and SageMaker, handling
AWS SigV4 signing and correct SSE conversion.
"""

import json
import os
import time
import uuid

import boto3
from botocore.config import Config
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

app = FastAPI()

ENDPOINT_NAME = os.environ["ENDPOINT_NAME"]
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

_client = None


def get_client():
    global _client
    if _client is None:
        _client = boto3.client(
            "sagemaker-runtime",
            region_name=AWS_REGION,
            config=Config(read_timeout=300, connect_timeout=10),
        )
    return _client


def call_sagemaker(messages: list, max_tokens: int = 1024) -> str:
    inputs = messages[-1]["content"] if messages else ""
    payload = json.dumps({"inputs": inputs, "parameters": {"max_new_tokens": max_tokens}})
    response = get_client().invoke_endpoint(
        EndpointName=ENDPOINT_NAME,
        ContentType="application/json",
        Body=payload,
    )
    result = json.loads(response["Body"].read())
    return result.get("generated_text", "")


@app.get("/v1/models")
def list_models():
    return {
        "object": "list",
        "data": [{"id": "apertus-70b", "object": "model", "created": 0, "owned_by": "local"}],
    }


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    messages = body.get("messages", [])
    stream = body.get("stream", False)
    max_tokens = body.get("max_tokens", 1024)

    try:
        content = call_sagemaker(messages, max_tokens)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

    completion_id = f"chatcmpl-{uuid.uuid4()}"
    created = int(time.time())

    if stream:
        def generate():
            # content chunk
            yield "data: " + json.dumps({
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": "apertus-70b",
                "choices": [{"delta": {"role": "assistant", "content": content}, "index": 0, "finish_reason": None}],
            }) + "\n\n"
            # finish chunk
            yield "data: " + json.dumps({
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": "apertus-70b",
                "choices": [{"delta": {}, "index": 0, "finish_reason": "stop"}],
            }) + "\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(generate(), media_type="text/event-stream")

    return JSONResponse({
        "id": completion_id,
        "object": "chat.completion",
        "created": created,
        "model": "apertus-70b",
        "choices": [{
            "message": {"role": "assistant", "content": content},
            "index": 0,
            "finish_reason": "stop",
        }],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    })
