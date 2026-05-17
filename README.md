# OpenWebUI + LiteLLM → Apertus-70B

OpenWebUI served locally, with LiteLLM as an OpenAI-compatible proxy routing to the [Apertus-70B SageMaker endpoint](../infra/apertus-70b-infra/).

```
Browser → OpenWebUI :3001 → LiteLLM :4000 → SageMaker (vLLM) → Apertus-70B-Instruct-2509
```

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

LiteLLM startup and a proxied request:

```
litellm  | LiteLLM: Proxy initialized with Config, Set models: ['apertus-70b']
litellm  | POST /v1/chat/completions - model: apertus-70b
litellm  | LiteLLM Router: selected deployment: sagemaker/apertus-llm-apertus-endpoint
litellm  | POST Request Sent from LiteLLM: POST https://runtime.sagemaker.us-east-1.amazonaws.com/endpoints/apertus-llm-apertus-endpoint/invocations
litellm  | 200 - model=apertus-70b, response_time=4.21s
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

## Troubleshooting

**Streaming broken with `sagemaker` provider:** Switch to the `openai` provider pointing directly at the SageMaker endpoint URL — vLLM exposes `/v1` natively. Replace `litellm/config.yaml`:

```yaml
model_list:
  - model_name: apertus-70b
    litellm_params:
      model: openai/apertus-70b
      api_base: https://runtime.sagemaker.us-east-1.amazonaws.com/endpoints/apertus-llm-apertus-endpoint/invocations
      api_key: ignored
```
