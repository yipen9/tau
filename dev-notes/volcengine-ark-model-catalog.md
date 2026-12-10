# Volcengine Ark coding model catalog support

Tau adds a built-in `volcengine-ark` provider for Volcengine Ark's
OpenAI-compatible coding endpoint:

- endpoint: `https://ark.cn-beijing.volces.com/api/coding/v3`
- API: `openai-completions` (standard `chat/completions` requests)
- environment variable: `ARK_API_KEY`
- saved credential name: `volcengine-ark`

The catalog entry is hand-written because the provider is not part of the
models.dev snapshot (`scripts/generate_models.py` only merges generated
inventories for providers it knows, so the static rows always survive).

The coding subscription serves four models, each documented with a
1,048,576-token context window:

- `GLM-5.4` (default model)
- `kimi-k3.1-pro`
- `deepseek-v4.1-flash`
- `glm-5.3-flash`

## Design decisions

- Model IDs are stored exactly as the endpoint accepts them, including the
  capitalized `GLM-5.4`. Tau never infers or renames provider model IDs.
- Input modalities are declared as text-only per model because the coding
  endpoint is text-focused; adjust `model_metadata.input` if the endpoint
  officially documents image support.
- No `thinking_levels`/`thinking_parameter` override is set. Tau therefore
  sends no reasoning-effort field and the models keep their server-side
  default reasoning behavior, which avoids guessing wire contracts that the
  aggregator may or may not accept per model.
- No cost metadata is recorded yet. Pricing is unknown/plan-specific, so the
  entry omits `cost` rather than inventing rates.
- Auth is plain API key (`auth_methods` default), stored under the separate
  `volcengine-ark` credential name so an Ark key never collides with another
  provider's credential.

## Verify

```bash
uv run pytest tests/test_provider_catalog.py tests/test_provider_config.py
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

After `/login volcengine-ark`, choose a `volcengine-ark` model from `/model` or
start Tau with `--provider volcengine-ark --model GLM-5.4`.
