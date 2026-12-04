# mini-rag

A minimal **RAG (Retrieval-Augmented Generation)** API for question answering, built with **FastAPI**.

Built step-by-step following [Abu Bakr Soliman's mini-rag course](https://github.com/bakrianoo/mini-rag) — one git branch per tutorial (`tut/001`, `tut/002`, …) — with my own upgrades on top (latest package versions, `uv` instead of `pip`/`conda`, extra tooling).

---

## Tech stack

| Tool | Why |
|------|-----|
| [uv](https://docs.astral.sh/uv/) | Python + package manager (replaces `pip`, `venv`, `conda`, `pip-tools`) — very fast, reproducible via `uv.lock` |
| Python **3.12** | Pinned in `.python-version` (uv downloads it automatically) |
| FastAPI | Web framework |
| Uvicorn | ASGI server that runs the FastAPI app |
| python-multipart | File uploads in FastAPI |
| pydantic-settings + python-dotenv | Load config from `.env` |
| Ruff (dev) | Linter + formatter |

---

## Requirements

- `git`
- `uv` (it will install the right Python version for you — no conda needed)

### Install on Arch Linux / CachyOS / EndeavourOS (what I use)

```bash
sudo pacman -Syu --needed git uv
uv --version
```

> **Using conda too?** If your shell auto-activates conda `(base)`, turn it off so it doesn't fight with the project's `.venv`:
> ```bash
> conda config --set auto_activate_base false
> ```
> (then open a new terminal)

### Install on other systems

```bash
# Ubuntu / Debian / WSL / macOS
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

---

## Installation

```bash
# 1) Clone
git clone https://github.com/yousefJooX/mini-rag-.git mini-rag
cd mini-rag/src

# 2) Create .venv + install Python 3.12 + all packages (exact versions from uv.lock)
uv sync

# 3) Environment variables
test -e .env || cp .env.example .env
```

Then open `.env` and fill in your own values (API keys etc.). `.env` is git-ignored — **never commit it**.

| Variable | Description |
|----------|-------------|
| `APP_NAME` | Application name |
| `APP_VERSION` | Application version |
| `OPENAI_API_KEY` | Your OpenAI API key |
| `NVIDIA_API_KEY` | Your NVIDIA NIM API key |
| `GEMINI_API_KEY` | Optional Google AI Studio key for the Gemini provider |
| `HF_TOKEN` | Optional Hugging Face token with permission to call Inference Providers |
| `SOVEREIGNEG_API_KEY` | Optional SovereignEG key for chat and embeddings |
| `MONGO_URI` | MongoDB connection string, using the host port `27007` and `authSource=admin` for the Compose setup |
| `MONGO_DATABASE` | Application database name, for example `mini-rag` |

> Whenever you add a new variable to `.env`, add it to `.env.example` too (with a fake value).

### Try the Gemini provider

Create an [API key in Google AI Studio](https://aistudio.google.com/apikey) and set `GEMINI_API_KEY` in `src/.env`. From `src/`, run `uv run python` and try:

```python
from helpers.config import get_settings
from stores.llm.providers import GeminiProvider

provider = GeminiProvider(api_key=get_settings().GEMINI_API_KEY)
with provider.client:
    print(provider.generate_text("What is RAG?", chat_history=[]))
    vector = provider.embed_text("Retrieval finds relevant document chunks.")
    print(len(vector) if vector else "No embedding returned")
```

### Choose Hugging Face models

The generation and embedding backends can be configured independently. Add a
[Hugging Face token](https://huggingface.co/settings/tokens) and uncomment the
settings for the tasks you want to enable in `src/.env`.

```dotenv
HF_TOKEN=
GENERATION_BACKEND=huggingface
GENERATION_MODEL_ID=Qwen/Qwen3-Next-80B-A3B-Instruct
EMBEDDING_BACKEND=huggingface
EMBEDDING_MODEL_ID=BAAI/bge-m3
EMBEDDING_MODEL_SIZE=1024
```

You can replace either model ID. Check the model card for Inference Providers
availability, the supported task, and the embedding dimension. If you already
indexed documents, rebuild their embeddings when changing the embedding model.

For a dedicated or self-hosted model, set `HF_GENERATION_URL` to the base URL of
its OpenAI-compatible chat server or `HF_EMBEDDING_URL` to its feature-extraction
endpoint (for example, the `/embed` URL of Text Embeddings Inference). The client
sends `HF_TOKEN` to the configured server for authentication.

FastAPI initializes the selected clients on startup. To try them directly
from `src/` without MongoDB, run `uv run python` and use the factory:

```python
from contextlib import ExitStack

from helpers.config import get_settings
from stores.llm.LLMProviderFactory import LLMProviderFactory

with ExitStack() as clients:
    factory = LLMProviderFactory(get_settings(), clients)
    generator = factory.create_generation_provider()
    if generator is not None:
        print(generator.generate_text("What is RAG?", chat_history=[]))
    embedder = factory.create_embedding_provider()
    if embedder is not None:
        vector = embedder.embed_text("Retrieval finds relevant document chunks.")
        print(len(vector) if vector else "No embedding returned")
```

### Use OpenRouter for chat or embeddings

Add your [OpenRouter API key](https://openrouter.ai/keys) to `src/.env` and choose
`openrouter` for either task or both.

```dotenv
OPENROUTER_API_KEY=
GENERATION_BACKEND=openrouter
GENERATION_MODEL_ID=openrouter/auto
EMBEDDING_BACKEND=openrouter
EMBEDDING_MODEL_ID=openai/text-embedding-3-small
EMBEDDING_MODEL_SIZE=1536
```

Use the full model ID from the [chat model catalog](https://openrouter.ai/models)
or the [embedding model catalog](https://openrouter.ai/docs/api/api-reference/embeddings/list-embeddings-models).
`openrouter/auto` lets OpenRouter choose a chat model. To choose a specific model,
set its ID in `GENERATION_MODEL_ID`. Set `EMBEDDING_MODEL_SIZE` to the selected
embedding model's output dimension and rebuild existing vectors when switching
embedding models. Use the factory example above to try both clients.

### Use SovereignEG for chat or embeddings

Create an API key in the SovereignEG dashboard. Set `SOVEREIGNEG_API_KEY` in
`src/.env` and choose `sovereigneg` for either task or both. For example:

```dotenv
SOVEREIGNEG_API_KEY=
GENERATION_BACKEND=sovereigneg
GENERATION_MODEL_ID=gpt-oss-20b
EMBEDDING_BACKEND=sovereigneg
EMBEDDING_MODEL_ID=Qwen/Qwen3-Embedding-0.6B
EMBEDDING_MODEL_SIZE=1024
```

Replace the backend settings for the tasks you want to switch. Use the model's
returned vector length for `EMBEDDING_MODEL_SIZE`. If you already have a vector
index, rebuild it after switching embedding models. You can test the selected
clients with the factory example above. For billing and hosting location, check
the model card in the [SovereignEG catalog](https://sovereigneg.com/models).

---

## Run models locally

Choose the embedding and generation backends independently. These examples
assume FastAPI runs directly on your machine and reaches both model servers on
loopback.

### Hugging Face E5 embeddings

Run Hugging Face Text Embeddings Inference (TEI) with the
[multilingual E5 base model](https://huggingface.co/intfloat/multilingual-e5-base).
This command uses the [x86-64 CPU image](https://huggingface.co/docs/text-embeddings-inference/en/supported_models)
and caches the model weights in a Docker volume.

```bash
docker run --rm -p 127.0.0.1:8080:80 \
  -v mini-rag-tei-cache:/data \
  ghcr.io/huggingface/text-embeddings-inference:cpu-1.10 \
  --model-id intfloat/multilingual-e5-base --pooling mean
```

Set these in `src/.env`. The app uses TEI's OpenAI-compatible embedding API.
The prefixes are required for E5 retrieval in both Arabic and English. Keep the
trailing spaces inside the quotes.

```dotenv
EMBEDDING_BACKEND=openai
EMBEDDING_MODEL_ID=intfloat/multilingual-e5-base
EMBEDDING_MODEL_SIZE=768
OPENAI_API_URL=http://127.0.0.1:8080/v1
OPENAI_API_KEY=local-tei
OPENAI_EMBEDDING_QUERY_PREFIX="query: "
OPENAI_EMBEDDING_DOCUMENT_PREFIX="passage: "
```

Restart FastAPI. After switching embedding models, rebuild each project's
index with `POST /api/v1/nlp/index/push/{project_id}` and
`{"do_reset": true}`. Use the same embedding model for the stored chunks and
search queries. Update the prefix settings when switching to a model that
expects a different input format. See the [TEI quick start](https://huggingface.co/docs/text-embeddings-inference/en/quick_tour).

### Ollama for answers

Install [Ollama](https://ollama.com/download), start `ollama serve` if the
server is down, and download a chat model such as
[`qwen3:4b`](https://ollama.com/library/qwen3:4b).

```bash
ollama pull qwen3:4b
```

```dotenv
GENERATION_BACKEND=ollama
GENERATION_MODEL_ID=qwen3:4b
# Override this if your Ollama server uses another address.
# OLLAMA_API_URL=http://127.0.0.1:11434/v1
```

Restart FastAPI and call the same `/api/v1/nlp/index/answer/{project_id}`
endpoint. You can use Ollama with your current embedding backend, or combine it
with local E5 to run both model calls on your machine. Changing generation
alone lets you reuse the existing vector index.

### Model failures and index rebuilds

Model errors from indexing, search, and answer requests include
`detail.operation` (`embedding` or `generation`). Rate limits return `429`,
provider unavailability returns `503`, timeouts return `504`, and other
provider failures return `502`. Index rebuilds serve the previous index until
the replacement is ready. `OPENAI_COMPATIBLE_TIMEOUT_SECONDS` controls the
timeout per SDK attempt for OpenAI-compatible providers, including NVIDIA,
OpenRouter, Ollama, and TEI.

When testing larger chunks, also review `DEFAULT_INPUT_MAX_CHARACTERS`. The
answer response includes the excerpts that fit in the generation prompt. For
example, try `4000` with five 500-character chunks and check the model's context
limit and the actual sources returned.

## Start MongoDB

From the repository root, prepare the Docker environment file.

```bash
cd docker
test -e .env || cp .env.example .env
```

Set `MONGO_USER` and `MONGO_PASSWORD` in `docker/.env`, then start MongoDB from `docker/`.
MongoDB is available on the local machine at `127.0.0.1:27007`.

```bash
docker compose up -d
```

The Compose credentials create the initial account when `docker/mongodb` is empty. For an existing database, manage accounts inside MongoDB with an existing administrator. Set `src/.env` to use a MongoDB account that can access the application database.

## Run the API

From `docker/`, move to `src/` and start Uvicorn.

```bash
cd ../src && uv run uvicorn main:app --reload --host 0.0.0.0 --port 5000
```

If port `5000` is already in use, change `--port` to an available port such as `5001`.
At startup the API ensures the project, chunk, and asset indexes exist in MongoDB.

- API: http://localhost:5000/api/v1/
- Interactive docs (Swagger): http://localhost:5000/docs

`uv run` uses the project's `.venv` automatically — no need to activate anything.
If you still want to activate it manually:

```bash
source .venv/bin/activate        # bash / zsh
source .venv/bin/activate.fish   # fish
```

---

## Managing packages with uv (cheat sheet)

| Task | Command |
|------|---------|
| Add a package (latest version) | `uv add <package>` |
| Add a dev-only tool | `uv add --dev <package>` |
| Remove a package | `uv remove <package>` |
| See which packages are outdated | `uv tree --outdated --depth 1` |
| Upgrade **everything** to latest | `uv lock --upgrade && uv sync` |
| Upgrade one package | `uv lock --upgrade-package <package> && uv sync` |
| Install exactly what's in the lock | `uv sync --locked` |
| Run any command inside the env | `uv run <cmd>` |
| Lint / format | `uv run ruff check .` / `uv run ruff format .` |

**Versioning rule:** `pyproject.toml` holds the packages, `uv.lock` pins the **exact** version of every package (including sub-dependencies). Always commit both.

### `requirements.txt` (for pip / Docker users only)

It is generated from `uv.lock` — don't edit it by hand. After adding/upgrading packages, regenerate it:

```bash
uv export --no-hashes --no-dev --no-emit-project -o requirements.txt
```

Without uv:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

---

## Optional: nicer terminal prompt

```bash
# bash
export PS1="\[\033[01;32m\]\u@\h:\w\n\[\033[00m\]\$ "
```

---

## Project progress

| Branch | Topic | My upgrades |
|--------|-------|-------------|
| `tut/001` | Project boilerplate: `.gitignore`, LICENSE, README, `.env.example`, `assets/` | — |
| `tut/002` | Requirements + first FastAPI endpoint | Switched to `uv` (`pyproject.toml` + `uv.lock`), latest package versions, Python 3.12, Ruff, Arch setup docs |

## License

[Apache 2.0](LICENSE)
