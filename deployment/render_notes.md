# Render Deployment Notes (FastAPI Backend)

This document describes how to deploy and verify the **FastAPI backend** on **Render** using settings verified from the repository.

> **Verification Status Notice**
> - **No `render.yaml` or `Dockerfile` exists in this repository.**
> - A live production Render service URL is **not stored in the repository**, and this guide does **not** claim that any live deployment is currently active or verified.
> - Deployment integration evidence in the repo consists of:
>   1. `.github/workflows/ci-cd.yml` (`deploy-backend` job triggers `curl -f -X POST "$RENDER_DEPLOY_HOOK"` on pushes to `main`).
>   2. `backend/database/connection.py` (auto-normalizes `postgres://` and `postgresql://` URLs to `postgresql+psycopg://` for cloud PostgreSQL).
>   3. `.env.example` comments referencing managed PostgreSQL on Render and Vercel CORS origins.
> - Any dashboard-only value you must confirm directly is explicitly marked **"To verify in Render dashboard"**.

---

## 1. Service Creation & GitHub Repository Connection

1. Sign in to the Render dashboard.
2. Create (or locate) a **Web Service** (**To verify in Render dashboard**).
3. Connect the GitHub repository:
   - Repository (verified `origin`): `https://github.com/Ujwal-Bamb/infosys-ai-knowledge-assistant-enterprise-gpt.git`
   - Branch: `main` (matches `.github/workflows/ci-cd.yml` trigger) — **To verify in Render dashboard**
4. Runtime environment: **Python 3** (Native Environment — no `Dockerfile` is present in this repo) — **To verify in Render dashboard**.

---

## 2. Repository-Verified Build & Start Settings

| Render Setting | Value Based on Repository | Verification Status |
| :--- | :--- | :--- |
| **Root Directory** | Leave empty / `.` (repository root) — **required** so Python can import `backend`, `ai_workflows`, and `ingestion_pipeline` | **Required by code structure** (To verify in Render dashboard) |
| **Language / Runtime** | Python `3.12` (matches `.github/workflows/ci-cd.yml`) | **To verify in Render dashboard** (set `PYTHON_VERSION=3.12.x` if Render defaults to another version) |
| **Build Command** | `pip install --upgrade pip && pip install -r backend/requirements.txt` | Based on `backend/requirements.txt` (**To verify in Render dashboard**) |
| **Start Command** | `uvicorn backend.api.main:app --host 0.0.0.0 --port $PORT` | Based on FastAPI app `app` in `backend/api/main.py` (**To verify in Render dashboard**) |
| **Health Check Path** | `/health` | Verified route in `backend/api/main.py` returning `{"status": "healthy"}` (**To verify in Render dashboard**) |
| **Auto-Deploy / Deploy Hook** | Either Render Auto-Deploy or GitHub Actions secret `RENDER_DEPLOY_HOOK` (invoked by `deploy-backend` job in `.github/workflows/ci-cd.yml`) | **To verify in Render dashboard** & GitHub repository secrets |

> **Why Root Directory Must Be `.` (Not `backend/`):**
> `backend/api/main.py` imports from top-level sibling packages `ai_workflows` and `ingestion_pipeline`. Setting Render's Root Directory to `backend/` will cause `ModuleNotFoundError: No module named 'ai_workflows'` unless `PYTHONPATH` is manually altered.

---

## 3. Required Render Environment Variables

Configure these in **Render Dashboard → Service → Environment** (never commit real values):

| Variable | Required? | Recommended Production Value / Placeholder | Source Verified |
| :--- | :--- | :--- | :--- |
| `DATABASE_URL` | **Yes** | `postgresql://YOUR_NEON_USER:YOUR_NEON_PASSWORD@YOUR_NEON_HOST/YOUR_DB?sslmode=require` (auto-normalized to `postgresql+psycopg://`) | `backend/database/connection.py` |
| `SECRET_KEY` | **Yes** | Unique 64-char hex secret (`python -c "import secrets; print(secrets.token_hex(32))"`) | `backend/auth/token.py` |
| `ALGORITHM` | No | `HS256` (default) | `backend/auth/token.py` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `30` (default) | `backend/auth/token.py` |
| `GEMINI_API_KEY` | **Yes** | `YOUR_GEMINI_API_KEY` (required at import time) | `backend/services/embedding_service.py`, `answer_service.py` |
| `LLM_MODEL` | No | `gemini-3.5-flash-lite` (default in code) | `ai_workflows/grounded_synthesis/answer_service.py` |
| `EMBEDDING_MODEL` | No | `gemini-embedding-001` (default in code) | `backend/services/embedding_service.py` |
| `EMBEDDING_DIMENSION` | No | `1536` (must match DB `vector(1536)` column) | `backend/database/models.py`, `embedding_service.py` |
| `R2_BUCKET_NAME` | **Yes** | `YOUR_R2_BUCKET_NAME` | `backend/services/document_service.py`, `main.py` |
| `R2_ENDPOINT_URL` | **Yes** | `https://YOUR_ACCOUNT_ID.r2.cloudflarestorage.com` | `document_service.py`, `main.py` |
| `R2_ACCESS_KEY_ID` | **Yes** | `YOUR_R2_ACCESS_KEY_ID` | `document_service.py`, `main.py` |
| `R2_SECRET_ACCESS_KEY` | **Yes** | `YOUR_R2_SECRET_ACCESS_KEY` | `document_service.py`, `main.py` |
| `MAX_UPLOAD_SIZE_MB` | No | `10` (default in code) | `backend/services/document_service.py` |
| `CORS_ORIGINS` | **Yes (prod)** | `https://YOUR_VERCEL_APP.vercel.app` (comma-separated; include `http://localhost:3000` only if needed for local testing against prod) | `backend/api/main.py` |
| `PYTHON_VERSION` | Optional | `3.12` (pin to match CI) — **To verify in Render dashboard** | `.github/workflows/ci-cd.yml` |

> **Do NOT rely on `.env.example` alone:** `.env.example` omits all four `R2_*` variables, which are mandatory for PDF upload, streaming, and deletion.
>
> **Unused variables from `.env.example`:** `APP_NAME`, `APP_ENV`, `DEBUG`, `API_V1_PREFIX`, `LLM_PROVIDER`, `STORAGE_PROVIDER`, `STORAGE_BUCKET`, and `UPLOAD_DIR` are not read by the runtime Python code.

---

## 4. Neon PostgreSQL & `pgvector` Configuration

The repository includes `neon.ts` (`auth: false`, 7-day TTL on new non-default branches), confirming Neon configuration exists in the project.

1. In the Neon dashboard, copy the connection string for your production branch (**To verify in Neon dashboard**).
2. Set `DATABASE_URL` in Render with SSL enabled (`?sslmode=require` as provided by Neon).
   - `backend/database/connection.py` automatically converts `postgres://` and `postgresql://` to `postgresql+psycopg://` and configures SQLAlchemy with `pool_pre_ping=True`, `pool_size=5`, and `max_overflow=10` (helpful when Neon serverless computes suspend and resume).
3. **One-time database initialization** (run locally against the target Neon URL with `venv` activated, or via Render Shell if available on your plan):
   ```bash
   python -m backend.database.init_db
   python -m backend.database.seed_roles
   python -m backend.database.seed_admin
   ```
   - `init_db` runs `CREATE EXTENSION IF NOT EXISTS vector;` and creates all tables.
   - `seed_roles` inserts `Admin` and `Employee`.
   - `seed_admin` securely prompts for the Admin password via `getpass`.
   - Note: FastAPI's `lifespan` runs `Base.metadata.create_all(bind=engine)` on startup, but it does **not** run `CREATE EXTENSION IF NOT EXISTS vector;` or seed roles/admins.
4. *(Optional)* To index PDFs already present in Cloudflare R2 without modifying R2:
   ```bash
   python -m backend.database.recover_r2_documents --dry-run
   python -m backend.database.recover_r2_documents --apply
   ```

---

## 5. GitHub Actions Deploy Hook Integration

Verified in `.github/workflows/ci-cd.yml`:

- The `deploy-backend` job runs **only** on `push` to `main` after both `backend-ci` and `frontend-ci` pass.
- It executes:
  ```bash
  curl -f -X POST "$RENDER_DEPLOY_HOOK"
  ```
- **To verify in Render dashboard & GitHub:**
  1. Copy the **Deploy Hook URL** from Render Service → Settings → Deploy Hook.
  2. Store it as a GitHub Actions secret named `RENDER_DEPLOY_HOOK` in Repository → Settings → Secrets and variables → Actions.
  3. Avoid duplicate deploys if Render's own Auto-Deploy is also enabled on `main` (disable one or keep intentionally).

---

## 6. Verifying the Deployed Backend

Replace `<YOUR_RENDER_BACKEND_URL>` with the actual service URL from the Render dashboard (**To verify in Render dashboard**):

1. **Root check:**
   ```bash
   curl https://<YOUR_RENDER_BACKEND_URL>/
   ```
   Expected: `{"message":"Infosys AI Knowledge Assistant API"}`

2. **Health check:**
   ```bash
   curl https://<YOUR_RENDER_BACKEND_URL>/health
   ```
   Expected: `{"status":"healthy"}`
   *(Note: `/health` verifies process liveness only, not live database connectivity.)*

3. **OpenAPI / Swagger UI:**
   Visit `https://<YOUR_RENDER_BACKEND_URL>/docs` to confirm routes load.

4. **Database & Auth smoke test:**
   - Test `POST /auth/login` with a valid account (returns `access_token`).
   - Test `GET /auth/me` with `Authorization: Bearer <token>`.
   - Test `GET /documents` with the token to confirm PostgreSQL connectivity.

5. **R2 PDF & RAG smoke test:**
   - Test `GET /documents/<id>/file` with a valid token (confirms R2 credentials and bucket access).
   - Test `POST /query` with a short question (confirms `pgvector` search + Gemini embedding & generation keys).

---

## 7. Deployment Logs & Troubleshooting

View logs in **Render Dashboard → Service → Logs**.

| Log / Error Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `ModuleNotFoundError: No module named 'ai_workflows'` (or `ingestion_pipeline`) | Render Root Directory was set to `backend/` instead of `.` | Clear Root Directory so it runs from repo root. |
| `ValueError: GEMINI_API_KEY is missing from .env` | Missing Gemini env var at startup import time | Add `GEMINI_API_KEY` in Render Environment and redeploy. |
| `ValueError: DATABASE_URL is not configured` | Missing `DATABASE_URL` | Add `DATABASE_URL` in Render Environment. |
| `Startup table creation warning: ...` | Neon DB paused, wrong credentials/SSL, or `pgvector` extension missing | Check `DATABASE_URL` and run `python -m backend.database.init_db`. |
| `R2 configuration is missing: ...` / `HTTP 500` on `/documents/{id}/file` | One or more `R2_*` env vars unset | Set `R2_BUCKET_NAME`, `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`. |
| `HTTP 502` on `/documents/{id}/file` | `boto3` failed fetching from R2 (invalid token, wrong endpoint, missing key) | Inspect Render logs for exact `R2 PDF retrieval failed ...` message. |
| `deploy-backend` CI job fails on `curl -f` | `RENDER_DEPLOY_HOOK` GitHub secret missing or revoked | Update `RENDER_DEPLOY_HOOK` in GitHub Actions secrets. |
| Free-tier cold start delays | Free Render instances spin down after inactivity (if on Free plan — **To verify in Render dashboard**) | Wait for wake-up or upgrade plan; consider uptime monitoring if needed. |
| `HTTP 400: File size exceeds 10 MB limit` | Uploaded PDF exceeds `MAX_UPLOAD_SIZE_MB` (default `10`) | Keep PDFs ≤ `10 MB` or raise `MAX_UPLOAD_SIZE_MB` on Render. |

---

## 8. Security Recommendations

- **Set explicit `CORS_ORIGINS`:** Never leave `CORS_ORIGINS` unset in production because `backend/api/main.py` defaults to `*` while setting `allow_credentials=True`. Restrict it strictly to your deployed Vercel origin(s).
- **Use a strong, unique `SECRET_KEY`:** Never reuse local dev secrets or CI dummy values. Rotate immediately if ever exposed.
- **Keep Cloudflare R2 private:** Do not enable public bucket access; all PDFs must flow through the authenticated `GET /documents/{doc_id}/file` endpoint.
- **Use least-privilege credentials:** Scope the R2 token to the single required bucket and rotate API keys periodically.
- **Disable or protect Swagger docs if required:** FastAPI exposes `/docs` and `/redoc` by default; confirm whether your environment should keep them enabled.
- **Add missing production hardening (pending backlog, not yet in code):**
  - Add a DB-backed readiness endpoint (e.g., `/ready` running `SELECT 1`).
  - Add rate limiting on `/auth/login` and `/query`.
  - Add an `HNSW` index on `document_chunks.embedding` as document count grows.
  - Ensure `database_backup/` dumps/CSVs are reviewed and removed from version control if they contain sensitive data.
- **Never print or commit secrets** in Render build commands, GitHub workflow files, or documentation.
