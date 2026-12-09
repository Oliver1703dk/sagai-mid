# SAGAI-MID

**Generative AI-Driven Middleware for Dynamic Runtime Interoperability**

A research prototype that uses LLMs to dynamically detect and resolve schema mismatches across heterogeneous service integrations (REST, GraphQL, MQTT/IoT) at runtime. Targeting the [SAGAI'26 workshop](https://www.iese.fraunhofer.de/en/events/sagai.html) at IEEE ICSA 2026, Amsterdam.

## Architecture

Five-layer FastAPI ASGI middleware pipeline:

```
Client Request (source schema)
    │
    ▼
┌─────────────────────────────────────┐
│  1. INPUT LAYER                     │  Route matching via SchemaRegistry
│  2. DETECTION MODULE                │  Structural diff + LLM semantic analysis
│  3. RESOLUTION ENGINE               │  DIRECT (per-request LLM) or CODEGEN (cached adapter)
│  4. SAFEGUARD LAYER                 │  Validation → Ensemble voting → Rule-based fallback
│  5. MONITORING                      │  Latency, tokens, accuracy, cache hit tracking
└─────────────────────────────────────┘
    │
    ▼
Downstream Service (target schema)
```

**Resolution strategies** (following [Falcao et al., ICSE 2026](https://arxiv.org/abs/2501.07783)):
- **DIRECT** — LLM transforms data on every request (2 LLM calls cold, 1 on mapping cache hit)
- **CODEGEN** — LLM generates a reusable Python adapter function, cached after first call (0 LLM calls on cache hit)

**Safeguard tiers:**
1. **Validation** — JSON Schema + Pydantic validation of LLM output
2. **Ensemble voting** — N parallel LLM calls with majority vote (self-consistency)
3. **Rule-based fallback** — Deterministic unit conversions, type coercions, field matching (always succeeds)

## Quick Start

### Prerequisites

- Python 3.11+
- An OpenAI API key (or OpenAI-compatible provider such as xAI)

### Installation

```bash
git clone https://github.com/<your-org>/llm-as-middleware.git
cd llm-as-middleware

python -m venv .venv
source .venv/bin/activate

pip install -e ".[dev]"
```

### Configuration

```bash
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

Environment variables:

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | *required* | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o` | Model to use for LLM calls |
| `OPENAI_BASE_URL` | — | Optional base URL for OpenAI-compatible providers (e.g., `https://api.x.ai/v1` for xAI Grok) |
| `GROK_API_KEY` | — | xAI Grok API key (when using xAI provider) |
| `LLM_TEMPERATURE` | `0.0` | Sampling temperature (0.0 for maximum determinism) |
| `LLM_MAX_RETRIES` | `3` | Retry count for failed LLM calls |
| `LLM_REQUEST_TIMEOUT` | `30.0` | Request timeout in seconds (auto-increased for reasoning models) |
| `REASONING_EFFORT` | `low` | Reasoning effort for GPT-5 family models (`none`, `low`, `medium`, `high`) |
| `ENSEMBLE_RUNS` | `3` | Number of parallel LLM calls for ensemble voting (Tier 2 safeguard) |
| `SAFEGUARD_CONFIDENCE_THRESHOLD` | `0.7` | Minimum confidence to accept mapping without ensemble |
| `CACHE_ENABLED` | `true` | Enable SHA-256 keyed mapping/code cache |
| `METRICS_ENABLED` | `true` | Enable in-memory metrics collection |
| `METRICS_BUFFER_SIZE` | `1000` | Max events in the metrics ring buffer |
| `LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

See `src/sagai_mid/config.py` for the full `Settings` class.

### Running the Middleware

```bash
uvicorn sagai_mid.app:app --reload
```

The app starts on `http://localhost:8000` by default. The middleware intercepts POST/PUT/PATCH requests to registered routes, runs the detect → resolve → safeguard pipeline, and forwards the transformed body to the downstream handler.

## API Endpoints

### Middleware Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check with registry and cache status |
| `GET` | `/metrics` | Aggregated pipeline metrics (latency, tokens, cache hit rate) |

#### `GET /health`

Returns the middleware status:

```json
{
  "status": "healthy",
  "version": "0.1.0",
  "registry_routes": 3,
  "cache_size": 2,
  "cache_enabled": true
}
```

#### `GET /metrics`

Returns aggregated metrics from the in-memory event buffer:

```json
{
  "total_requests": 42,
  "error_count": 1,
  "error_rate": 0.024,
  "mean_latency_ms": 12450.0,
  "p95_latency_ms": 18200.0,
  "total_tokens": 85000,
  "cache_hit_rate": 0.65,
  "strategy_counts": {"CODEGEN": 30, "DIRECT": 12},
  "safeguard_counts": {"PASS_THROUGH": 35, "ENSEMBLE": 5, "FALLBACK": 2},
  "buffer_size": 42,
  "buffer_capacity": 1000
}
```

### Mock Service Endpoints

Three mock services are included for development and evaluation:

#### Weather REST API (`/mock/weather`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/mock/weather/v1` | Sample weather data in v1 format (flat, Celsius, ISO 8601) |
| `GET` | `/mock/weather/v2` | Sample weather data in v2 format (nested, Fahrenheit, Unix epoch) |
| `POST` | `/mock/weather/ingest` | Ingest weather data (target for transformation) |
| `GET` | `/mock/weather/schema/{version}` | JSON Schema for `v1` or `v2` |

#### IoT Sensor REST Bridge (`/mock/sensor`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/mock/sensor/latest` | Latest sensor reading (Celsius, ISO timestamp) |
| `POST` | `/mock/sensor/readings` | Submit a sensor reading |

#### Stock GraphQL (`/graphql`)

A Strawberry GraphQL endpoint with queries:

```graphql
query {
  stock(symbol: "AAPL") {
    tickerSymbol
    companyName
    lastPrice
    priceChange
    percentChange
    tradingVolume
    marketCap
  }
  allStocks { tickerSymbol lastPrice }
}
```

### Response Headers

On transformed requests, the middleware attaches metadata headers:

| Header | Description |
|---|---|
| `X-SAGAI-Transformed` | `true` if the body was transformed |
| `X-SAGAI-Strategy` | Resolution strategy used (`DIRECT` or `CODEGEN`) |
| `X-SAGAI-Latency-Ms` | Pipeline latency in milliseconds |
| `X-SAGAI-Total-Tokens` | Total LLM tokens consumed |
| `X-SAGAI-Cache-Hit` | `true` if mapping/code was served from cache |
| `X-SAGAI-Safeguard-Method` | Safeguard tier that produced the result (`PASS_THROUGH`, `ENSEMBLE`, `FALLBACK`) |
| `X-SAGAI-Error` | Present only on pipeline failure (`pipeline_failed`) |

### Request Headers

| Header | Description |
|---|---|
| `X-SAGAI-Strategy` | Override the resolution strategy for this request (`DIRECT` or `CODEGEN`) |

## How It Works

### Route Registration

Routes are registered in the `SchemaRegistry` with source/target JSON Schemas:

```python
from sagai_mid.middleware.registry import SchemaRegistry, RouteConfig
from sagai_mid.resolution import ResolutionStrategy

registry = SchemaRegistry()
registry.register("/api/weather/ingest", RouteConfig(
    source_schema=weather_v1_schema,   # JSON Schema dict
    target_schema=weather_v2_schema,   # JSON Schema dict
    source_name="weather_v1",
    target_name="weather_v2",
    strategy=ResolutionStrategy.CODEGEN,
))
```

Two matching modes:
- **Exact match**: `/api/weather/ingest` matches only that path
- **Prefix match**: `/proxy/weather` matches `/proxy/weather/forecast`, `/proxy/weather/history`, etc.

### Pipeline Flow

1. **Input Layer** — `SchemaRegistry.lookup()` matches the request path to a `RouteConfig` containing source/target schemas. Non-registered routes and non-JSON bodies pass through untouched.

2. **Detection Module** — The structural detector performs a recursive JSON Schema diff (field missing/extra, type mismatches, nesting differences). The semantic detector sends both schemas to the LLM to identify naming mismatches (e.g., `camelCase` ↔ `snake_case`) and unit mismatches (e.g., Celsius ↔ Fahrenheit). Results are merged with semantic findings taking priority.

3. **Resolution Engine** — Either DIRECT (LLM transforms data per-request) or CODEGEN (LLM generates a Python adapter function, compiled via `exec()` and cached). The cache key is `(SHA-256(source_schema), SHA-256(target_schema))`.

4. **Safeguard Layer** — Three tiers: (1) JSON Schema validation of the output, (2) ensemble voting with N parallel LLM calls if validation fails, (3) deterministic rule-based fallback with known unit conversions and type coercions if ensemble also fails.

5. **Monitoring** — Records `ResolutionEvent` entries (route, strategy, cache hit, safeguard method, latency, tokens, errors) into a bounded ring buffer. Exposed via `/metrics`.

### Graceful Degradation

- If the LLM call fails → structural detection results remain valid
- If resolution fails → original request body is forwarded unchanged
- If validation fails → ensemble voting is triggered
- If ensemble fails → rule-based fallback produces best-effort output
- The pipeline never blocks a request — worst case, the original body passes through

## Testing

269 tests covering all pipeline layers: unit tests for each module (detection, resolution, safeguards, middleware, cache, config, LLM client, monitoring), integration tests for the full detect → resolve → safeguard pipeline, golden scenario tests validating all 10 evaluation fixtures, and evaluation metric tests for pass@1, field F1, value accuracy, and cost calculations.

```bash
pytest                          # all 269 tests
pytest tests/unit/            # unit tests
pytest tests/integration/     # integration tests
pytest tests/golden/          # golden scenario tests
pytest tests/evaluation/      # evaluation metric tests
pytest -k "test_name"         # single test by name
pytest --cov=sagai_mid        # with coverage
```

## Evaluation Benchmarks

Run the full benchmark suite against a real LLM API:

```bash
# Default: 10 scenarios × 2 strategies × 2 modes × 3 runs = 120 runs
python tests/evaluation/run_benchmark.py

# Quick test with a single strategy
python tests/evaluation/run_benchmark.py --runs 1 --strategy CODEGEN

# Specific scenario(s)
python tests/evaluation/run_benchmark.py --scenario scenario_01_weather_version

# Different model
python tests/evaluation/run_benchmark.py --model gpt-5 --timeout 120

# xAI Grok provider
python tests/evaluation/run_benchmark.py \
  --model grok-4.1-fast \
  --base-url https://api.x.ai/v1 \
  --provider xai

# Reasoning model with effort control
python tests/evaluation/run_benchmark.py \
  --model gpt-5-nano \
  --reasoning-effort medium \
  --timeout 120

# Generate markdown report from saved results
python tests/evaluation/generate_report.py
```

Benchmark CLI options:

| Flag | Default | Description |
|---|---|---|
| `--runs` | `3` | Runs per scenario-strategy-mode combination |
| `--strategy` | both | `DIRECT`, `CODEGEN`, or both |
| `--scenario` | all 10 | Specific scenario ID(s) |
| `--no-safeguards` | off | Only run without safeguards |
| `--cache` | off | Share cache between runs within a scenario |
| `--model` | `gpt-4o` | LLM model name |
| `--base-url` | — | OpenAI-compatible API base URL |
| `--provider` | auto | Provider label for reports (`openai` or `xai`) |
| `--temperature` | `0.0` | Sampling temperature |
| `--timeout` | `30.0` | Request timeout (auto-increased for reasoning models) |
| `--reasoning-effort` | `low` | Reasoning effort for GPT-5 family |
| `--delay` | `1.0` | Delay between runs (rate limiting) |
| `--output-dir` | `results/` | Output directory for JSON + Markdown results |

Results are saved to `results/` as timestamped JSON (`benchmark_YYYYMMDD_HHMMSS.json`) and Markdown reports.

### Evaluation Metrics

| Category | Metrics |
|---|---|
| **Correctness** | pass@1 (exact match), field F1 (precision/recall), value accuracy, detection precision/recall |
| **Performance** | Total/detect/resolve/safeguard latency (mean, P50, P95), token consumption |
| **Reliability** | Consistency across runs (std dev), ensemble/fallback trigger rates |
| **Cost** | Total tokens consumed, estimated USD cost per model, cache hit rate |

### 10 Evaluation Scenarios

| # | Scenario | Protocol | Mismatch Types |
|---|----------|----------|----------------|
| 1 | Weather API version migration | REST | Nesting, unit, name, type |
| 2 | IoT sensor → analytics | REST/IoT | Unit (°C → °F), name |
| 3 | Stock ticker REST → GraphQL | REST/GraphQL | Name (camelCase ↔ snake_case) |
| 4 | Multi-sensor aggregation | REST/IoT | Cardinality, aggregate |
| 5 | Date format bridging | REST | Type (ISO 8601 → Unix epoch) |
| 6 | Nested device → flat log | REST | Nesting (flatten) |
| 7 | Metric name normalization | REST | Semantic (OpenTelemetry naming) |
| 8 | Missing optional fields | REST | Field missing/extra, defaults |
| 9 | Array ↔ single value | REST | Cardinality |
| 10 | Combined complex | REST | All types combined |

Each scenario is a self-contained JSON fixture in `tests/golden/` with source/target schemas, sample input, golden reference output, and expected mismatches.

## Linting

```bash
ruff check src/ tests/
ruff format src/ tests/
```

## Project Structure

```
src/sagai_mid/
├── app.py                    # FastAPI app factory + module-level app, /health, /metrics
├── config.py                 # Pydantic Settings (env vars, @lru_cache singleton)
├── llm/
│   ├── client.py             # AsyncOpenAI wrapper (structured outputs, model adaptation)
│   └── schemas.py            # Pydantic models (MismatchReport, SchemaMapping, AdapterCode, etc.)
├── detection/
│   ├── __init__.py           # detect() pipeline entry point + _merge_mismatches()
│   ├── structural.py         # Deterministic JSON Schema diff (<1ms)
│   └── semantic.py           # LLM-powered naming/unit mismatch detection
├── resolution/
│   ├── __init__.py           # resolve() pipeline, ResolutionStrategy, ResolutionResult
│   ├── direct.py             # DIRECT strategy (per-request LLM transform)
│   ├── codegen.py            # CODEGEN strategy (LLM generates Python adapter)
│   └── cache.py              # SHA-256 keyed mapping + code cache
├── safeguards/
│   ├── __init__.py           # safeguard() pipeline, SafeguardMethod, SafeguardResult
│   ├── validator.py          # JSON Schema + Pydantic validation (Tier 1)
│   ├── ensemble.py           # Majority-vote ensemble voting (Tier 2)
│   └── fallback.py           # Deterministic rule-based fallback (Tier 3)
├── middleware/
│   ├── registry.py           # SchemaRegistry + RouteConfig (exact + prefix matching)
│   └── transform.py          # TransformMiddleware (BaseHTTPMiddleware)
├── evaluation/
│   ├── models.py             # BenchmarkConfig, BenchmarkReport, metrics models
│   ├── metrics.py            # Pure metric functions (pass@1, field F1, value accuracy)
│   ├── runner.py             # BenchmarkRunner orchestrator + TrackedLLMClient
│   └── report.py             # Markdown report generator (4 tables for paper Section V)
├── monitoring/
│   └── metrics.py            # MetricsCollector (bounded deque), ResolutionEvent, MetricsSummary
├── prompts/                  # System prompts as editable .txt files
│   ├── detect_mismatch.txt   # Schema comparison prompt
│   ├── generate_mapping.txt  # Field-level mapping prompt
│   ├── generate_adapter.txt  # Python adapter code generation prompt
│   └── transform_data.txt    # Per-request data transformation prompt
└── mock_services/
    ├── __init__.py           # load_schema() helper + SCHEMAS_DIR
    ├── weather_rest.py       # Weather REST mock (v1/v2/ingest/schema)
    ├── sensor_mqtt.py        # IoT sensor REST bridge mock
    ├── stock_graphql.py      # Strawberry GraphQL stock ticker
    └── schemas/              # JSON Schema files for mock services
        ├── weather_v1.json
        ├── weather_v2.json
        ├── sensor_reading.json
        ├── analytics_reading.json
        ├── stock_rest.json
        └── stock_graphql.json

tests/
├── conftest.py               # Shared fixtures (schemas, mock LLM client)
├── unit/                     # Unit tests for each module
├── integration/              # Integration tests (full pipeline, mock services)
├── golden/                   # Golden scenario tests (10 JSON fixtures)
│   ├── conftest.py           # load_golden() + SCENARIO_IDS
│   └── scenario_*.json       # Self-contained test scenarios
└── evaluation/
    ├── run_benchmark.py      # CLI: run benchmarks against real API
    ├── generate_report.py    # CLI: generate markdown from benchmark JSON
    ├── test_metrics.py       # Unit tests for metric functions
    ├── test_report.py        # Unit tests for report generation
    └── test_runner.py        # Unit tests for benchmark runner
```

## Tech Stack

| Component | Technology |
|---|---|
| Framework | FastAPI + Uvicorn (async ASGI) |
| LLM | OpenAI Python SDK (`openai>=1.60`) with structured outputs (`.parse()`) |
| Validation | Pydantic v2 + jsonschema (Draft 2020-12) |
| Configuration | pydantic-settings (env vars + `.env` file) |
| HTTP | httpx (async client) |
| Testing | pytest + pytest-asyncio + pytest-cov, respx (HTTP mocking), strawberry-graphql |
| Evaluation | deepdiff (structural comparison) + custom metrics |
| Linting / Types | ruff (check + format, target Python 3.11), mypy |
| Build | hatchling |

## Paper

Targeting the **2nd International Workshop on Software Architecture and Generative AI (SAGAI'26)**, co-located with IEEE ICSA 2026 at Vrije Universiteit Amsterdam, June 22–23, 2026.

- Paper source: `paper/main.tex` (IEEE IEEEtran conference format, 8 pages)
- Submission deadline: February 13, 2026 (AoE)
- Submission: [EasyChair](https://easychair.org/conferences?conf=icsa2026)

## License

Research prototype — see repository for details.
