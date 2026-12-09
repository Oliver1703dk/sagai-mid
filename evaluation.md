# SAGAI-MID Evaluation Matrix

Multi-provider evaluation for the ICSA SAGAI 2026 paper.

## Supported Providers

| Provider | Model ID | Size | Input $/M | Output $/M | Structured Outputs |
|----------|----------|------|-----------|------------|--------------------|
| OpenAI | `gpt-4o` | Large | $2.50 | $10.00 | Yes (`.parse()`) |
| OpenAI | `gpt-5` | Large | $1.25 | $10.00 | Yes (`.parse()`) |
| OpenAI | `gpt-5.2` | Large | $1.75 | $14.00 | Yes (`.parse()`) |
| OpenAI | `gpt-5-nano` | Small | $0.05 | $0.40 | Yes (`.parse()`) |
| xAI | `grok-4-1-fast-reasoning` | Large (reasoning) | $0.20 | $0.50 | Yes (`.parse()`) |
| xAI | `grok-4-1-fast-non-reasoning` | Large (no CoT) | $0.20 | $0.50 | Yes (`.parse()`) |

xAI Grok uses the same `AsyncOpenAI` client with `base_url="https://api.x.ai/v1"`.
Structured outputs via `.parse()` with Pydantic models are supported on all listed models.

## Environment Setup

```bash
# .env file
OPENAI_API_KEY=sk-...          # OpenAI key (required)
GROK_API_KEY=xai-...           # xAI key (required for Grok models)
```

When `--base-url` points to `x.ai`, the client automatically uses `GROK_API_KEY` instead of `OPENAI_API_KEY`.

## CLI Commands

### OpenAI GPT-4o (baseline)

```bash
python tests/evaluation/run_benchmark.py \
  --model gpt-4o \
  --runs 3
```

### OpenAI GPT-5

```bash
python tests/evaluation/run_benchmark.py \
  --model gpt-5 \
  --runs 3
```

### OpenAI GPT-5.2

```bash
python tests/evaluation/run_benchmark.py \
  --model gpt-5.2 \
  --runs 3
```

### OpenAI GPT-5-nano

```bash
python tests/evaluation/run_benchmark.py \
  --model gpt-5-nano \
  --runs 3
```

### xAI Grok 4.1 Fast (reasoning)

```bash
python tests/evaluation/run_benchmark.py \
  --model grok-4-1-fast-reasoning \
  --base-url https://api.x.ai/v1 \
  --runs 3
```

### xAI Grok 4.1 Fast (non-reasoning)

```bash
python tests/evaluation/run_benchmark.py \
  --model grok-4-1-fast-non-reasoning \
  --base-url https://api.x.ai/v1 \
  --runs 3
```

## Quick Sanity Test (1 scenario, 1 run)

```bash
python tests/evaluation/run_benchmark.py \
  --model gpt-4o \
  --runs 1 \
  --scenario scenario_01_weather_version \
  --no-safeguards \
  --strategy DIRECT
```

## Full Evaluation (all providers)

```bash
# OpenAI models
for model in gpt-4o gpt-5 gpt-5.2 gpt-5-nano; do
  python tests/evaluation/run_benchmark.py \
    --model "$model" \
    --runs 3 \
    --output-dir "results/$model"
done

# xAI models (uses GROK_API_KEY from .env)
for model in grok-4-1-fast-reasoning grok-4-1-fast-non-reasoning; do
  python tests/evaluation/run_benchmark.py \
    --model "$model" \
    --base-url https://api.x.ai/v1 \
    --runs 3 \
    --output-dir "results/$model"
done
```

## Generating Reports

```bash
python tests/evaluation/generate_report.py results/gpt-4o/benchmark_*.json
python tests/evaluation/generate_report.py results/grok-4-1-fast-reasoning/benchmark_*.json
```

## Estimated Costs per Full Run (10 scenarios x 3 runs x 2 strategies x 2 modes = 120 runs)

| Model | Input $/M | Output $/M | Est. Total |
|-------|-----------|------------|------------|
| gpt-4o | $2.50 | $10.00 | ~$5-10 |
| gpt-5 | $1.25 | $10.00 | ~$4-8 |
| gpt-5.2 | $1.75 | $14.00 | ~$6-11 |
| gpt-5-nano | $0.05 | $0.40 | ~$0.10-0.20 |
| grok-4-1-fast-reasoning | $0.20 | $0.50 | ~$0.15-0.30 |
| grok-4-1-fast-non-reasoning | $0.20 | $0.50 | ~$0.15-0.30 |

## CLI Reference

```
usage: run_benchmark.py [-h] [--runs RUNS] [--strategy {DIRECT,CODEGEN} ...]
                        [--scenario SCENARIO ...] [--no-safeguards] [--cache]
                        [--model MODEL] [--base-url BASE_URL]
                        [--provider PROVIDER] [--temperature TEMPERATURE]
                        [--delay DELAY] [--output-dir OUTPUT_DIR]

  --model MODEL         Model name (default: gpt-4o)
  --base-url BASE_URL   OpenAI-compatible API base URL
  --provider PROVIDER   Provider label for reports (auto-detected if omitted)
```
