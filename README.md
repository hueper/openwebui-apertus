# OpenWebUI + LiteLLM → Apertus-70B

OpenWebUI served locally, with LiteLLM as an OpenAI-compatible proxy routing to the [Apertus-70B SageMaker endpoint](https://github.com/hueper/apertus-70b-infra) via a thin adapter service.

```
Browser → OpenWebUI :3001 → LiteLLM :4000 → adapter :8080 → SageMaker (vLLM) → Apertus-70B-Instruct-2509
```

The adapter (`adapter/`) handles AWS SigV4 signing and correct SSE conversion. LiteLLM's built-in sagemaker provider has a streaming bug where it receives the model response but emits only an empty finish chunk — the adapter fixes this by owning the SageMaker call and building the SSE stream directly.

## Prerequisites

- Docker + Docker Compose
- AWS credentials with `sagemaker:InvokeEndpoint` on `apertus-llm-apertus-endpoint`
- The Apertus endpoint must be running (it's ephemeral — start it first)

## Start the endpoint

```bash
aws lambda invoke \
  --function-name apertus-llm-start-endpoint \
  --payload '{}' response.json
# Takes 10–15 min to reach InService
```

## Run

```bash
# from this directory — AWS credentials must be set in the shell or in ../.env
export $(grep -E 'AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY|AWS_REGION' ../.env | xargs)
docker compose up
```

Open `http://localhost:3001`, create an account, select **apertus-70b** from the model dropdown.

## What it looks like

A request flowing through the full stack:

```
adapter-1   | INFO:     172.26.0.2:54321 - "POST /v1/chat/completions HTTP/1.1" 200 OK
litellm-1   | LiteLLM Router: selected deployment: openai/apertus-70b
litellm-1   | POST Request Sent from LiteLLM: POST http://adapter:8080/v1/chat/completions
litellm-1   | INFO: 172.26.0.3:44990 - "POST /v1/chat/completions HTTP/1.1" 200 OK
```

![OpenWebUI with Apertus-70B](docs/screenshot.png)

## Stop

```bash
docker compose down

# Stop the SageMaker endpoint to avoid ~$16/hr idle cost:
aws lambda invoke \
  --function-name apertus-llm-stop-endpoint \
  --payload '{}' response.json
```

## Notes

The adapter replaces LiteLLM's built-in `sagemaker` provider. LiteLLM remains in the stack as the routing and management layer; the adapter handles the SageMaker-specific concerns (AWS signing, response format translation). This separation means swapping in a different backend (e.g. a local Ollama model) only requires a config change in `litellm/config.yaml`.
