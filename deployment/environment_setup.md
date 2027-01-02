# Local Environment Setup Guide

This guide walks through setting up and running **Infosys AI Knowledge Assistant (Enterprise GPT)** locally using the **verified repository configuration and source code** as the source of truth.

> **Source-of-Truth Legend**
> - **Verified in repository:** Directly confirmed in source files, `.env.example`, `backend/requirements.txt`, `frontend/package.json`, or `.github/workflows/ci-cd.yml`.
> - **Requires local setup / external account:** Must be provisioned or confirmed by you on your machine or cloud account.

---

## 1. Project Overview & Technology Stack

**Infosys AI Knowledge Assistant (Enterprise GPT)** is a full-stack Retrieval-Augmented Generation (RAG) web application. Authenticated users ask natural-language questions against uploaded internal PDFs and receive grounded, page-cited answers backed by PostgreSQL + `pgvector`, Cloudflare R2, and Google Gemini.

| Layer | Technology (Verified in Repository) | Source Reference |
| :--- | :--- | :--- |
| **Backend API** | Python **3.12**, FastAPI, Uvicorn (`uvicorn[standard]`), `python-multipart` | `.github/workflows/ci-cd.yml`, `backend/requirements.txt` |
| **Frontend UI** | Node.js **20**, Next.js **^14.2.15** (App Router), React **^18.3.1**, TypeScript **^5.6.3**, Tailwind CSS **^3.4.14** | `.github/workflows/ci-cd.yml`, `frontend/package.json` |
| **Database & Vector Store** | PostgreSQL with `pgvector` extension, SQLAlchemy, `psycopg[binary]` (v3) | `backend/requirements.txt`, `backend/database/connection.py`, `enable_pgvector.py` |
| **PDF Parsing** | PyMuPDF (`pymupdf`) | `backend/requirements.txt`, `ingestion_pipeline/document_parsing/pdf_parser.py` |
| **AI SDK & Models** | `google-genai` — default embedding model `gemini-embedding-001` (`1536` dims); default LLM `gemini-3.5-flash-lite` (`temperature=0.1`) | `backend/services/embedding_service.py`, `ai_workflows/grounded_synthesis/answer_service.py` |
| **Object Storage** | Cloudflare R2 (S3-compatible API via `boto3`) | `backend/requirements.txt`, `backend/services/document_service.py`, `backend/api/main.py` |
| **Auth & Security** | `passlib==1.7.4`, `bcrypt==4.0.1`, `python-jose[cryptography]` (`HS256` JWT), `email-validator` | `backend/requirements.txt`, `backend/auth/security.py`, `backend/auth/token.py` |
| **Testing & Linting** | `pytest`, `httpx`, `ruff` | `backend/requirements.txt`, `pyproject.toml`, `.github/workflows/ci-cd.yml` |
| **Optional Evaluation** | `ragas` & `pandas` (not listed in `backend/requirements.txt`) | `tests/rag_evaluation/run_ragas_eval.py` |

> **Note:** `alembic` and `pydantic-settings` appear in `backend/requirements.txt`, but no Alembic migration directory or `pydantic-settings` imports are currently used in the repository.

---

## 2. Prerequisites & Required Software

Install or prepare the following before starting:

- **Git** (to clone the repository)
- **Python 3.12** (version verified in `.github/workflows/ci-cd.yml`)
- **Node.js 20+** and **npm** (version verified in `.github/workflows/ci-cd.yml`)
- **PostgreSQL with the `pgvector` extension** — either:
  - A managed **Neon PostgreSQL** database (recommended for cloud parity; `neon.ts` is present in the repository root), or
  - A local PostgreSQL instance with `pgvector` installed (for example, via Docker with a `pgvector`-enabled PostgreSQL image)
- **Google Gemini API key** (from Google AI Studio / Google Cloud)
- **Cloudflare R2 bucket and S3-compatible API credentials** (required at runtime for PDF upload, preview streaming, and deletion)

---

## 3. Repository Cloning & Directory Structure

Clone the repository (verified `origin` remote URL):

```bash
git clone https://github.com/Ujwal-Bamb/infosys-ai-knowledge-assistant-enterprise-gpt.git
cd infosys-ai-knowledge-assistant-enterprise-gpt
```

Key directories and files:

```text
infosys-ai-knowledge-assistant-enterprise-gpt/
├── .env.example                    # Backend environment variable template
├── .github/workflows/ci-cd.yml     # GitHub Actions CI/CD (Python 3.12, Node 20, Render deploy hook)
├── enable_pgvector.py              # Standalone script to enable pgvector extension
├── neon.ts                         # Optional Neon CLI config (auth: false, 7d TTL non-default branches)
├── pyproject.toml                  # Ruff linter config (target py312, ignores B008)
├── ai_workflows/
│   ├── grounded_synthesis/answer_service.py   # Gemini LLM client & grounded prompt
│   └── rag_retrieval/retrieval_service.py     # pgvector cosine distance search
├── backend/
│   ├── requirements.txt            # Python dependencies
│   ├── api/main.py                 # FastAPI app, CORS, lifespan, REST routes
│   ├── auth/                       # JWT, bcrypt, RBAC dependencies, auth services
│   ├── database/                   # SQLAlchemy models, connection, init/seed/recovery scripts
│   └── services/                   # Document, embedding, audit services & Pydantic schemas
├── deployment/
│   ├── environment_setup.md        # This file
│   ├── render_notes.md             # Render backend deployment notes
│   └── vercel_notes.md             # Vercel frontend deployment notes
├── frontend/
│   ├── package.json                # Next.js 14 scripts & dependencies
│   ├── next.config.mjs             # Next.js configuration
│   ├── app/                        # App Router pages ((auth) and (dashboard))
│   ├── components/                 # Sidebar, Header, SourceCard, UI primitives
│   ├── context/AuthContext.tsx     # JWT session restore & auth state
│   └── lib/api.ts                  # Typed fetch client using NEXT_PUBLIC_API_URL
├── ingestion_pipeline/
│   ├── chunking/text_chunker.py
│   ├── document_parsing/pdf_parser.py
│   └── embedding_jobs/embedding_job.py
└── tests/
    ├── access_control_tests/       # Automated pytest tests (in-memory SQLite)
    ├── functional_tests/           # Phase 3 pytest suite + manual diagnostic scripts
    ├── ingestion_tests/            # R2 recovery pytest suite + manual scripts
    ├── retrieval_tests/            # Manual pgvector/retrieval scripts
    └── rag_evaluation/             # RAGAS dataset and runner
```

---

## 4. Python Virtual Environment & Backend Dependencies

Run from the **repository root**:

```bash
python -m venv venv
```

Activate the virtual environment:

- **Windows (PowerShell):**
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
- **Linux / macOS:**
  ```bash
  source venv/bin/activate
  ```

Upgrade `pip` and install backend dependencies:

```bash
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

*(Optional for development checks matching CI)*:

```bash
pip install ruff
```

---

## 5. Frontend Dependency Installation

From the repository root:

```bash
cd frontend
npm install
cd ..
```

*(For reproducible installs matching `.github/workflows/ci-cd.yml`, you can use `npm ci` inside `frontend/`.)*

---

## 6. Environment Variable Configuration

### A. Backend (`.env` at Repository Root)

Copy `.env.example` to `.env`:

- **Windows (PowerShell):**
  ```powershell
  Copy-Item .env.example .env
  ```
- **Linux / macOS:**
  ```bash
  cp .env.example .env
  ```

`.env` is gitignored (`.gitignore` excludes `.env` and `.env.*`, except `.env.example`). **Never commit real secrets.**

#### Runtime Environment Variables (Verified in Source Code)

| Variable | Required? | Default in Code | Where Read | Description / Placeholder |
| :--- | :--- | :--- | :--- | :--- |
| `DATABASE_URL` | **Yes** | None (raises `ValueError`) | `backend/database/connection.py`, `enable_pgvector.py` | PostgreSQL URL. `postgres://` and `postgresql://` are auto-normalized to `postgresql+psycopg://` by `connection.py`. |
| `SECRET_KEY` | **Yes** | `""` (raises `ValueError` on token sign/verify) | `backend/auth/token.py` | Secret used to sign/verify JWT tokens. Generate with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `ALGORITHM` | No | `HS256` | `backend/auth/token.py` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `30` | `backend/auth/token.py` | Access token lifetime in minutes. |
| `GEMINI_API_KEY` | **Yes** (or `LLM_API_KEY`) | None (raises `ValueError` at import time!) | `backend/services/embedding_service.py`, `ai_workflows/grounded_synthesis/answer_service.py` | Google Gemini API key. Code checks `GEMINI_API_KEY` first, then falls back to `LLM_API_KEY`. |
| `LLM_API_KEY` | Optional fallback | None | `embedding_service.py`, `answer_service.py` | Alternate variable read only if `GEMINI_API_KEY` is unset. |
| `LLM_MODEL` | No | `gemini-3.5-flash-lite` | `ai_workflows/grounded_synthesis/answer_service.py` | Gemini generation model ID. |
| `EMBEDDING_MODEL` | No | `gemini-embedding-001` | `backend/services/embedding_service.py` | Gemini embedding model ID. |
| `EMBEDDING_DIMENSION` | No | `1536` | `backend/database/models.py`, `backend/services/embedding_service.py` | Vector dimension. Must match the `document_chunks.embedding` column width in PostgreSQL. |
| `R2_BUCKET_NAME` | **Yes** (for PDF ops) | None | `backend/services/document_service.py`, `backend/api/main.py`, `recover_r2_documents.py` | Private Cloudflare R2 bucket name. **Not listed in `.env.example` — add manually.** |
| `R2_ENDPOINT_URL` | **Yes** (for PDF ops) | None | `document_service.py`, `main.py`, `recover_r2_documents.py` | Cloudflare R2 S3-compatible endpoint (`https://<ACCOUNT_ID>.r2.cloudflarestorage.com`). **Add manually.** |
| `R2_ACCESS_KEY_ID` | **Yes** (for PDF ops) | None | `document_service.py`, `main.py`, `recover_r2_documents.py` | Cloudflare R2 API token Access Key ID. **Add manually.** |
| `R2_SECRET_ACCESS_KEY` | **Yes** (for PDF ops) | None | `document_service.py`, `main.py`, `recover_r2_documents.py` | Cloudflare R2 API token Secret Access Key. **Add manually.** |
| `MAX_UPLOAD_SIZE_MB` | No | `10` | `backend/services/document_service.py` | Max PDF upload size in MB (non-positive or invalid values fall back to `10`). |
| `CORS_ORIGINS` | Recommended | `*` | `backend/api/main.py` | Comma-separated allowed origins (e.g., `http://localhost:3000`). Set explicitly in production. |

> **Important Discrepancy vs. `.env.example`:**
> - **Missing from `.env.example`:** `R2_BUCKET_NAME`, `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, and `R2_SECRET_ACCESS_KEY` are required by the actual runtime code for uploading, streaming, and deleting PDFs, but are omitted from `.env.example`.
> - **Present in `.env.example` but currently unused in runtime code:** `APP_NAME`, `APP_ENV`, `DEBUG`, `API_V1_PREFIX`, `LLM_PROVIDER`, `STORAGE_PROVIDER`, `STORAGE_BUCKET`, and `UPLOAD_DIR`.

Example root `.env` template (placeholders only):

```env
# Database (use your Neon URL or local PostgreSQL+pgvector URL)
DATABASE_URL=postgresql+psycopg://YOUR_DB_USER:YOUR_DB_PASSWORD@localhost:5432/infosys_ai

# CORS
CORS_ORIGINS=http://localhost:3000

# Authentication & JWT Security
SECRET_KEY=REPLACE_WITH_64_CHAR_HEX_SECRET
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Google Gemini API
GEMINI_API_KEY=REPLACE_WITH_YOUR_GEMINI_API_KEY
LLM_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSION=1536

# Cloudflare R2 Object Storage (required for PDF upload/preview/delete)
R2_BUCKET_NAME=REPLACE_WITH_YOUR_R2_BUCKET_NAME
R2_ENDPOINT_URL=https://REPLACE_WITH_ACCOUNT_ID.r2.cloudflarestorage.com
R2_ACCESS_KEY_ID=REPLACE_WITH_YOUR_R2_ACCESS_KEY_ID
R2_SECRET_ACCESS_KEY=REPLACE_WITH_YOUR_R2_SECRET_ACCESS_KEY

# Upload limit
MAX_UPLOAD_SIZE_MB=10
```

### B. Frontend (`frontend/.env.local`)

Create `frontend/.env.local` (also ignored by `.gitignore`):

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

| Variable | Required? | Default in Code | Where Read | Description |
| :--- | :--- | :--- | :--- | :--- |
| `NEXT_PUBLIC_API_URL` | Recommended | `http://localhost:8000` | `frontend/lib/api.ts:2` | Base URL of the FastAPI backend (no trailing slash). |

---

## 7. PostgreSQL / Neon and `pgvector` Setup

1. **Provision PostgreSQL:**
   - **Option A — Neon PostgreSQL (managed cloud):** Create a Neon project and database in the Neon dashboard. Copy the PostgreSQL connection string (including `sslmode=require` if provided by Neon) into `DATABASE_URL`.
     - Note: `backend/database/connection.py` automatically rewrites `postgres://` and `postgresql://` to `postgresql+psycopg://`.
     - Note: `enable_pgvector.py` uses `psycopg.connect(database_url)` directly (it does **not** strip `+psycopg`), so if you use `postgresql+psycopg://` in `.env`, run `python -m backend.database.init_db` instead of `enable_pgvector.py`, or pass a plain `postgresql://` URL when running `enable_pgvector.py`.
   - **Option B — Local PostgreSQL + `pgvector`:** Ensure your local PostgreSQL server has the `pgvector` extension binaries installed and create your target database (e.g., `infosys_ai`).
2. **Enable `pgvector` and create tables** (from repository root with `venv` activated):

```bash
python -m backend.database.init_db
```

   This runs `CREATE EXTENSION IF NOT EXISTS vector;` and creates all 6 tables (`roles`, `users`, `documents`, `document_chunks`, `audit_logs`, `query_history`).
   If upgrading an older `document_chunks` table without the vector column, run:

```bash
python -m backend.database.add_embedding_column
```

3. **Seed default roles (`Admin` and `Employee`):**

```bash
python -m backend.database.seed_roles
```

4. **Provision an Admin account (interactive CLI only — never via public API):**

```bash
python -m backend.database.seed_admin
```

   The script prompts for name, email, and hidden password via `getpass`. Public registration (`POST /auth/register`) always assigns the `Employee` role.

5. *(Optional)* **Recover existing PDFs already in Cloudflare R2 into PostgreSQL:**

```bash
# Preview only (read-only on both R2 and DB)
python -m backend.database.recover_r2_documents --dry-run

# Apply recovery (R2 remains read-only; default access_scope is admin_only)
python -m backend.database.recover_r2_documents --apply
```

---

## 8. Google Gemini API Configuration

1. Generate an API key in Google AI Studio / Google Cloud.
2. Set `GEMINI_API_KEY` in `.env` (no quotes needed).
3. Verify the configured model variables match models accessible by your key:
   - `EMBEDDING_MODEL=gemini-embedding-001`
   - `EMBEDDING_DIMENSION=1536`
   - `LLM_MODEL=gemini-3.5-flash-lite`
4. **Startup warning:** Both `backend/services/embedding_service.py` and `ai_workflows/grounded_synthesis/answer_service.py` instantiate `genai.Client(api_key=...)` **at module import time**. If neither `GEMINI_API_KEY` nor `LLM_API_KEY` is set, the FastAPI backend will fail to start immediately with `ValueError("GEMINI_API_KEY is missing from .env")`.

---

## 9. Cloudflare R2 Configuration

PDFs are stored in a **private** Cloudflare R2 bucket and streamed through the authenticated backend endpoint `GET /documents/{doc_id}/file` (using `boto3` with `region_name="auto"`).

1. Create a private R2 bucket in your Cloudflare dashboard.
2. Create an R2 API Token with **Object Read & Write** permissions scoped to that bucket.
3. Copy the following values into your root `.env` (never commit them):
   - `R2_BUCKET_NAME`
   - `R2_ENDPOINT_URL` (format: `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`)
   - `R2_ACCESS_KEY_ID`
   - `R2_SECRET_ACCESS_KEY`
4. Keep public bucket access **disabled**. The backend handles access control (`all_users` vs. `admin_only`) and returns `403 Forbidden` to unauthorized employees while logging `document_access_denied` in `audit_logs`.

---

## 10. Starting the Application

### Terminal 1 — Start the FastAPI Backend (from repository root)

```bash
uvicorn backend.api.main:app --reload --host 0.0.0.0 --port 8000
```

Local URLs:
- Root: `http://localhost:8000/`
- Health check: `http://localhost:8000/health`
- Interactive OpenAPI docs (Swagger UI): `http://localhost:8000/docs`

### Terminal 2 — Start the Next.js Frontend (from `frontend/`)

```bash
cd frontend
npm run dev
```

Local URL:
- Web application: `http://localhost:3000`

---

## 11. Health Checks & Verification

1. **Backend liveness check:**
   ```bash
   curl http://localhost:8000/health
   ```
   Expected response:
   ```json
   {"status":"healthy"}
   ```
   *(Note: `/health` only confirms the FastAPI process is running; it does not currently query PostgreSQL.)*

2. **Database & `pgvector` check:**
   Run from the repository root with `venv` activated:
   ```bash
   python -m tests.retrieval_tests.test_pgvector
   ```

3. **Lint & automated tests (matching CI patterns):**
   ```bash
   ruff check backend/ ai_workflows/ ingestion_pipeline/
   python -m pytest tests/access_control_tests tests/functional_tests/test_phase3_history_and_dashboard.py tests/ingestion_tests/test_recover_r2_documents.py -v
   ```
   *(The automated suites in `tests/access_control_tests/` use an isolated in-memory SQLite database via `conftest.py`.)*

4. **End-to-end manual check:**
   - Open `http://localhost:3000/login` and sign in with your seeded `Admin` account.
   - Upload a small text-based PDF (≤ `10 MB`) via **Upload Document** (`/upload`).
   - Confirm it appears in **Document Management** (`/documents`) and opens in the inline preview modal.
   - Ask a question in **Chat Assistant** (`/chat`) and click a cited source to verify the PDF opens at `#page=<N>`.

---

## 12. Common Setup Errors & Troubleshooting

| Error / Symptom | Likely Cause | Solution |
| :--- | :--- | :--- |
| `ValueError: DATABASE_URL is not configured in the .env file` | Missing `.env` at repo root or blank `DATABASE_URL` | Copy `.env.example` to `.env` in the repository root and set `DATABASE_URL`. |
| `psycopg.ProgrammingError` / invalid scheme when running `enable_pgvector.py` | `DATABASE_URL` uses SQLAlchemy prefix `postgresql+psycopg://` | `enable_pgvector.py` calls `psycopg.connect()` directly. Use `python -m backend.database.init_db` instead (it uses SQLAlchemy + `connection.py` normalization). |
| `ValueError: GEMINI_API_KEY is missing from .env` on startup | Missing `GEMINI_API_KEY` and `LLM_API_KEY` | Set `GEMINI_API_KEY` in root `.env`. |
| `ValueError: SECRET_KEY is not configured in the .env file` on login | Blank `SECRET_KEY` | Generate a 64-character hex secret and set `SECRET_KEY` in root `.env`. |
| `RuntimeError: Cloudflare R2 environment variables are missing` on upload | `R2_BUCKET_NAME` or `R2_ENDPOINT_URL` missing | Add all four `R2_*` variables to root `.env`. |
| `HTTP 502` on `GET /documents/{id}/file` | Wrong R2 credentials, bucket name, or missing object key | Check backend terminal logs for the exact `boto3` error; verify all four `R2_*` vars and object key. |
| `HTTP 400: File size exceeds 10 MB limit` (note: UI allows up to 50 MB) | Frontend validates 50 MB while backend defaults to `MAX_UPLOAD_SIZE_MB=10` | Upload a PDF ≤ `10 MB`, or raise `MAX_UPLOAD_SIZE_MB` in `.env` (restart backend). |
| Upload shows success toast even when backend failed | Known caveat in `frontend/app/(dashboard)/upload/page.tsx` (`catch` simulates success) | Check browser DevTools Network tab (`POST /documents/upload` status) and backend logs to confirm real ingestion. |
| `Unable to connect to backend server at http://localhost:8000` | Backend not running or wrong `NEXT_PUBLIC_API_URL` | Start Uvicorn on port `8000` and verify `frontend/.env.local`. Restart `npm run dev` after editing `.env.local`. |
| Browser CORS error | Origin missing from `CORS_ORIGINS` | Ensure `http://localhost:3000` is in `CORS_ORIGINS` (or unset locally) and restart backend. |
| `HTTP 400: No readable text found in the PDF` | Scanned / image-only PDF | PyMuPDF extracts embedded text only (no OCR). Test with a selectable-text PDF. |
| `bcrypt` errors or version mismatch | Wrong `bcrypt` version installed | Ensure `passlib==1.7.4` and `bcrypt==4.0.1` from `backend/requirements.txt`. |
| `Startup table creation warning: ...` in logs | Database unreachable or `pgvector` extension not yet enabled | Enable `pgvector` on Postgres and verify `DATABASE_URL` connectivity/SSL settings. |
