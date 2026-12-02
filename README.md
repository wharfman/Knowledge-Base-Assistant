# Knowledge Base Assistant

**Chat with your own documents.** Point it at a folder of Markdown or text files and ask
questions in plain language. Answers are grounded in your files and cite the passages they
came from.

![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)

Knowledge Base Assistant is a self-hosted retrieval-augmented generation (RAG) app with a
chat UI, a REST API and a CLI. It uses PostgreSQL for everything search-related, so there
is no separate vector database to run.

## Features

- **Hybrid search.** Combines semantic vector search (pgvector) with BM25 keyword search
  and fuses them with reciprocal rank fusion, so both meaning-based and exact-term
  questions find the right passages.
- **Cited answers.** Every answer lists the files and sections it was drawn from.
- **Incremental sync.** Re-indexing embeds only new or changed files and removes deleted
  ones. Your source files are never modified.
- **Structure-aware chunking.** Markdown heading paths (`Guide > Install > Windows`) are
  kept with each chunk for better retrieval and clearer citations.
- **Conversational.** Follow-up questions use recent chat history, and answers render as
  Markdown, including tables and code.
- **Runs anywhere PostgreSQL does.** Local Docker for development, or a managed service
  such as Azure Database for PostgreSQL.

## How it works

```text
            ┌──────────── ingest ────────────┐
 data/*.md  │ chunk → embed → store          │   PostgreSQL
 data/*.txt └────────────────────────────────┘   (pgvector + full-text)
                                                        │
 question ──► vector search ─┐                          │
          └─► BM25 search ───┴─► rank fusion ──► top passages ──► LLM ──► answer + sources
```

1. **Ingest:** files in `data/` are split into chunks, embedded with OpenAI, and stored
   with both a vector and a full-text index.
2. **Retrieve:** each question runs both a vector search and a BM25 keyword search, and
   the two rankings are merged with reciprocal rank fusion.
3. **Answer:** the best passages and recent chat history are sent to the model, which
   answers using only that context and cites its sources.

## Quick start

**Requirements:** Python 3.12, Node.js 20.9+, Docker, and an
[OpenAI API key](https://platform.openai.com/api-keys).

```bash
# 1. Start PostgreSQL with pgvector
docker compose up -d postgres

# 2. Install the backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure: copy the template, then set OPENAI_API_KEY in .env
cp .env.example .env

# 4. Add your documents to data/ and index them
python main.py validate          # optional dry run: no API calls, no database writes
python main.py ingest

# 5. Start the API
uvicorn api:app --reload --port 8000
```

In a second terminal, start the web app:

```bash
cd frontend
npm ci
npm run dev
```

Open **http://localhost:3000** and start asking questions.

> [!NOTE]
> Ingestion calls the OpenAI embeddings API and is billed to your account. Unchanged files
> are skipped on later runs, so only new or edited files cost anything.

## Usage

### Web app

Ask questions in the chat, expand **retrieved sources** under an answer to see where it
came from, and use **Sync documents** in the sidebar after changing files in `data/`.
Conversations are saved in your browser.

### Command line

| Command | What it does |
| --- | --- |
| `python main.py validate` | Checks and chunks every file offline; no API key or database needed |
| `python main.py ingest` | Syncs `data/` into the database (add, update, remove) |
| `python main.py query "..."` | Asks a single question from the terminal |
| `python main.py reset` | Deletes the index so everything is re-embedded on the next ingest |

### REST API

| Endpoint | Description |
| --- | --- |
| `GET /api/health` | Database status, whether an API key is set, document counts |
| `GET /api/documents` | Files in `data/` and whether each is indexed |
| `POST /api/ingest` | Runs a sync (one at a time) |
| `POST /api/chat` | `{"question": "...", "history": [...]}` → `{"answer": "...", "sources": [...]}` |

Interactive documentation is available at **http://localhost:8000/docs**.

## Configuration

Backend settings live in `.env` at the repository root (see [`.env.example`](.env.example)).

| Variable | Default | Description |
| --- | --- | --- |
| `OPENAI_API_KEY` | — | **Required** for ingesting and answering |
| `DATABASE_URL` | local Docker database | SQLAlchemy connection URL |
| `DATABASE_CONNECT_TIMEOUT` | `10` | Seconds to wait when connecting to the database |
| `OPENAI_GENERATION_MODEL` | `gpt-5.6-terra` | Model that writes answers |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Model that embeds documents and questions |
| `DATA_DIR` | `./data` | Folder to index (scanned recursively) |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated origins allowed to call the API |

The frontend reads `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`) from
`frontend/.env.local`, which is only needed if the API runs elsewhere.

> [!WARNING]
> Keep `OPENAI_API_KEY` in the backend `.env` only. Any variable starting with
> `NEXT_PUBLIC_` is exposed to the browser.

### Using a managed database

Any PostgreSQL 13+ server with the `vector` extension works. For **Azure Database for
PostgreSQL – Flexible Server**:

1. Under **Server parameters**, add `VECTOR` to `azure.extensions`.
2. Under **Networking**, allow your client IP.
3. Create a database (for example `rag`) and point `DATABASE_URL` at it:

   ```dotenv
   DATABASE_URL=postgresql+psycopg://USER:PASSWORD@SERVER.postgres.database.azure.com:5432/rag?sslmode=require
   ```

   URL-encode the password if it contains special characters.

4. Run `python main.py ingest`. Tables and indexes are created automatically.

## Development

```bash
pytest                          # backend tests
ruff check .                    # lint

cd frontend
npm run typecheck
npm run build
```

The backend is built from small, swappable components. `src/interface/` defines the
contracts (datastore, indexer, retriever, response generator, evaluator), `src/impl/`
holds the current implementations, and `src/rag_pipeline.py` wires them together. To
use a different vector store or model provider, implement the matching interface.

```text
api.py            FastAPI app
main.py           CLI
src/
  interface/      component contracts
  impl/           PostgreSQL datastore, chunker, retriever, OpenAI answer generator
  ingestion.py    incremental sync
frontend/app/     Next.js chat UI
tests/            pytest suite
```

## Limitations

- Supports `.md`, `.markdown` and `.txt` only. Convert PDFs, Word files and HTML first.
- Files are identified by file name, so two files with the same name in different
  subfolders will overwrite each other.
- Embeddings are fixed at 1,536 dimensions by the database schema.
- `RAG_TOP_K` is read but not yet used; each question retrieves 6 passages.
- The answer prompt in `src/impl/response_generator.py` is written for the AWS sample
  corpus. Make it domain-neutral before using other content.
- The API has **no authentication**. Run it on a trusted network only.

## Security and privacy

Document chunks and questions are sent to OpenAI for embedding and answering, so only
index content your OpenAI account is allowed to process. Retrieved text is treated as
untrusted in the prompt to reduce prompt-injection risk, and the chat UI never renders raw
HTML from answers. The database credentials in `docker-compose.yml` are for local
development only.

## Troubleshooting

<details>
<summary><b>The API reports the database as offline</b></summary>

For local Docker, check that the container is healthy:

```bash
docker compose ps
docker compose logs postgres
```

For a managed database, check the firewall rule for your current IP and that
`DATABASE_URL` has no leftover placeholders. Run
`python -c "from src.impl import Datastore; print(Datastore().ping())"` to test the
connection directly.

</details>

<details>
<summary><b>No documents are indexed</b></summary>

Make sure supported files are in `DATA_DIR`, then run `python main.py validate` to see
what will be indexed, followed by `python main.py ingest`.

</details>

<details>
<summary><b>The browser can't reach the API</b></summary>

Check that the API is listening on port 8000, that `NEXT_PUBLIC_API_URL` points to it,
and that the frontend's origin is listed in `CORS_ORIGINS`. Restart both servers after
changing configuration.

</details>

<details>
<summary><b>OpenAI requests fail</b></summary>

Confirm `OPENAI_API_KEY` is set in the root `.env` and that your account has access to the
configured models. `/api/health` shows whether a key is set but does not verify it.

</details>

<details>
<summary><b><code>docker</code> is not recognized on Windows</b></summary>

Install and start Docker Desktop, then open a new terminal. Installing a VS Code extension
or the Python `docker` package does not install the Docker engine.

</details>
