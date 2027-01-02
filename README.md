# Infosys: AI Knowledge Assistant (Enterprise GPT)

[![Python](https://img.shields.io/badge/Python-3.12-3776AB.svg?style=flat&logo=python&logoColor=white)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Frontend-Next.js%2014-000000.svg?style=flat&logo=next.js&logoColor=white)](https://nextjs.org)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%20%2B%20pgvector-336791.svg?style=flat&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Google Gemini](https://img.shields.io/badge/AI-Google%20Gemini-4285F4.svg?style=flat&logo=google&logoColor=white)](https://ai.google.dev/)
[![Cloudflare R2](https://img.shields.io/badge/Storage-Cloudflare%20R2-F38020.svg?style=flat&logo=cloudflare&logoColor=white)](https://www.cloudflare.com/developer-platform/r2/)

An end-to-end **Enterprise Retrieval-Augmented Generation (RAG)** knowledge assistant that I independently designed, built, integrated, and tested. The application allows authenticated users to ask natural-language questions against uploaded internal PDF documents and receive concise, grounded answers with **clickable page-level source citations**, cosine similarity scores, and strict abstention when sufficient evidence is absent.

> **Project Ownership:** This project was developed independently by me (**Ujwal Bamb**) from initial architecture design and database modeling through backend APIs, RAG pipeline implementation, frontend UI, automated testing, and CI/CD configuration.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Problem Statement](#2-problem-statement)
3. [Project Objectives](#3-project-objectives)
4. [Key Features](#4-key-features)
5. [System Architecture](#5-system-architecture)
6. [Technology Stack](#6-technology-stack)
7. [Project Directory Structure](#7-project-directory-structure)
8. [End-to-End Workflow](#8-end-to-end-workflow)
9. [Data Ingestion and Document Processing](#9-data-ingestion-and-document-processing)
10. [Text Extraction and Preprocessing](#10-text-extraction-and-preprocessing)
11. [Document Chunking](#11-document-chunking)
12. [Embedding Generation](#12-embedding-generation)
13. [Vector Database and Retrieval](#13-vector-database-and-retrieval)
14. [LLM Integration](#14-llm-integration)
15. [Retrieval-Augmented Generation (RAG)](#15-retrieval-augmented-generation-rag)
16. [Prompt Engineering](#16-prompt-engineering)
17. [Conversational Question Answering](#17-conversational-question-answering)
18. [Source Attribution and Citations](#18-source-attribution-and-citations)
19. [Backend Implementation](#19-backend-implementation)
20. [Frontend Implementation](#20-frontend-implementation)
21. [Installation and Setup](#21-installation-and-setup)
22. [Environment Variables](#22-environment-variables)
23. [How to Run the Project](#23-how-to-run-the-project)
24. [Example Questions and Expected Behaviour](#24-example-questions-and-expected-behaviour)
25. [Testing and Evaluation](#25-testing-and-evaluation)
26. [Error Handling](#26-error-handling)
27. [Security and Privacy Considerations](#27-security-and-privacy-considerations)
28. [Limitations](#28-limitations)
29. [Future Improvements](#29-future-improvements)
30. [Individual Project Development and Contributions](#30-individual-project-development-and-contributions)
31. [Skills and Technical Learnings](#31-skills-and-technical-learnings)

---

## 1. Project Overview

**Infosys: AI Knowledge Assistant (Enterprise GPT)** is a full-stack AI/ML web application that turns static internal PDF documents into a searchable, citation-backed conversational knowledge base.

Instead of relying on keyword-only search or allowing a general-purpose LLM to answer from unverified parametric memory, I engineered a custom RAG pipeline directly on top of **PostgreSQL with `pgvector`**, **Cloudflare R2**, **PyMuPDF**, **Google Gemini**, **FastAPI**, and **Next.js 14**. Every response is generated strictly from retrieved document chunks above a configurable cosine similarity threshold, and every citation links back to the exact PDF page stored in Cloudflare R2.

---

## 2. Problem Statement

Organizations accumulate large volumes of internal knowledge across PDF policy manuals, standard operating procedures (SOPs), engineering guides, and compliance documents. This creates several practical problems:

- **Information Fragmentation:** Relevant rules and procedures are buried inside multi-page PDFs across different departments.
- **Ineffective Keyword Search:** Literal text search fails when users phrase questions naturally, use synonyms, or combine concepts from a policy.
- **Hallucination Risk in Standalone LLMs:** Using an ungrounded LLM for internal policy questions risks fabricated figures, outdated assumptions, and unverified guidance.
- **Lack of Traceability:** Answers without page-level source attribution cannot be audited or verified against the original document.
- **Access Control Gaps:** Internal document management requires separating regular users from administrators who are authorized to upload or delete knowledge-base documents.

---

## 3. Project Objectives

I set out to independently build a cohesive system that achieves the following engineering goals:

1. **Grounded Question Answering:** Answer user questions strictly from retrieved internal PDF passages, explicitly abstaining when supporting evidence is insufficient.
2. **Verifiable Page-Level Citations:** Preserve physical PDF page numbers through extraction, chunking, embedding, retrieval, and deduplication, and expose clickable PDF page links in the UI.
3. **Unified Storage Architecture:** Keep relational metadata (users, roles, documents, query history) and 1,536-dimensional vector embeddings inside a single PostgreSQL database using `pgvector`.
4. **Durable Cloud Document Storage:** Store original PDFs in S3-compatible Cloudflare R2 storage so files persist independently of backend compute restarts and can be streamed inline.
5. **Role-Based Access Control (RBAC):** Protect all APIs with JWT bearer authentication, bcrypt password hashing, and server-side `Admin` authorization guards.
6. **Maintainable End-to-End Engineering:** Pair the application with automated `pytest` suites, a RAGAS evaluation harness, and a GitHub Actions CI/CD workflow.

---

## 4. Key Features

- **JWT Authentication & RBAC:**
  - Public registration strictly assigns the `Employee` role (no role escalation via API payload).
  - Out-of-band administrator provisioning via interactive CLI script (`backend/database/seed_admin.py`).
  - Salted `bcrypt` password hashing via `passlib` and `HS256` JWT tokens via `python-jose`.
  - Authenticated password change endpoint verifying the existing password and enforcing a 72-byte bcrypt ceiling.
- **Admin-Only PDF Ingestion & Management:**
  - Validates `.pdf` extension, non-empty content, `access_scope` (`all_users` or `admin_only`), and configurable file size (`MAX_UPLOAD_SIZE_MB`, default `10 MB`).
  - Uploads raw PDFs to a private Cloudflare R2 bucket with rollback cleanup if downstream processing fails.
  - Enforces server-side `access_scope` filtering on document listing, PDF streaming (`403 Forbidden` for unauthorized employees), dashboard stats, and `pgvector` retrieval.
  - Supports inline PDF streaming and cascading deletion (`ON DELETE CASCADE`).
- **Page-Aware Extraction & Boundary-Safe Chunking:**
  - Uses `PyMuPDF` (`pymupdf`) to extract text page by page with 1-based page numbers.
  - Splits each page independently with overlapping sliding windows (`chunk_size=1000`, `chunk_overlap=200` during upload; defaults `850`/`150` in `chunk_text`) while backing up to the last whitespace boundary so words are not cut mid-word.
- **Asymmetric Gemini Embeddings & `pgvector` Search:**
  - Generates 1,536-dimensional embeddings using `gemini-embedding-001` via the `google-genai` SDK.
  - Uses `task_type="RETRIEVAL_DOCUMENT"` for indexing and `task_type="RETRIEVAL_QUERY"` for user queries.
  - Filters candidates with PostgreSQL `pgvector` cosine distance (`<=>`), enforcing similarity `>= 0.60` (`distance <= 0.40`) and optional case-insensitive department filtering.
- **Grounded Synthesis & Clickable Citations:**
  - Uses Google Gemini (`gemini-3.5-flash-lite` by default) at `temperature=0.1` with strict negative-constraint prompting.
  - Deduplicates returned citations by `(document_title, page_number)`.
  - Opens cited PDFs directly in a new browser tab at `#page=<page_number>` via `SourceCard.tsx`.
- **Audit Logging & Query History:**
  - Records non-sensitive security and admin events (`user_registered`, `login_succeeded`, `login_failed`, `password_changed`, `document_uploaded`, `document_deleted`, `document_access_denied`) in `audit_logs`.
  - Persists every query, answer, department filter, serialized sources JSON, and `has_sufficient_evidence` flag in `query_history`.
  - Enforces per-user isolation on viewing and deleting query history.
  - Computes real dashboard metrics (`total_documents`, `total_departments`, `user_recent_queries_count`, `answered_rate`).

---

## Screenshots

| Login & JWT Authentication | Chat Workspace & Clickable Citations |
| :---: | :---: |
| ![Login UI](docs/screenshots/login_ui.png) | ![Chat Citations UI](docs/screenshots/chat_citations_ui.png) |

| PDF Upload & Ingestion | Deployment Architecture |
| :---: | :---: |
| ![PDF Ingestion UI](docs/screenshots/pdf_ingestion_ui.png) | ![Deployment Architecture](docs/screenshots/deployment_architecture.png) |

---

## 5. System Architecture

I designed a decoupled full-stack architecture with clear separation between the frontend client, backend API, ingestion pipeline, RAG workflows, relational/vector database, object storage, and external Gemini API.

```mermaid
flowchart TD
    subgraph Client ["Frontend (Next.js 14 App Router / TypeScript)"]
        UI_Chat["Chat Workspace (/chat)"]
        UI_Docs["Documents & Upload (/documents, /upload)"]
        UI_Dash["Dashboard & History (/, /recent-queries)"]
        UI_Auth["Auth Context & JWT Storage"]
    end

    subgraph API ["Backend API (FastAPI / Uvicorn)"]
        Auth_API["/auth/* (Register, Login, Me, Change Password)"]
        Doc_API["/documents/* (List, Upload, Delete, Stream PDF)"]
        Query_API["/query (RAG Orchestrator)"]
        Hist_API["/queries/history & /analytics/dashboard-stats"]
        RBAC["JWT & require_admin Guards"]
    end

    subgraph Ingestion ["Ingestion Pipeline"]
        PDF["PyMuPDF Page Extractor"]
        Chunker["Boundary-Aware Page Chunker"]
        EmbJob["Batch Embedding Job (batch_size=50)"]
    end

    subgraph Storage ["Persistence Layer"]
        PG[("PostgreSQL + pgvector\n(users, roles, documents, document_chunks, query_history)")]
        R2["Cloudflare R2\n(Private S3-Compatible PDF Bucket)"]
    end

    subgraph AI ["Google Gemini API (google-genai SDK)"]
        EmbModel["gemini-embedding-001 (1536-dim)"]
        LLM["gemini-3.5-flash-lite (temp=0.1)"]
    end

    UI_Auth --> Auth_API
    UI_Docs -->|"Admin PDF Upload"| RBAC
    RBAC --> Doc_API
    Doc_API -->|"put_object / get_object / delete_object"| R2
    Doc_API --> PDF
    PDF --> Chunker
    Chunker --> PG
    EmbJob --> EmbModel
    EmbJob --> PG

    UI_Chat -->|"Question + Optional Department + top_k"| Query_API
    Query_API -->|"RETRIEVAL_QUERY"| EmbModel
    EmbModel -->|"Query Vector"| PG
    PG -->|"Top-k Chunks (similarity >= 0.60)"| Query_API
    Query_API -->|"Constrained Prompt + Context"| LLM
    LLM -->|"Cited Answer"| Query_API
    Query_API -->|"Save QueryHistory"| PG
    Query_API -->|"Answer + Deduplicated Sources"| UI_Chat
    UI_Chat -->|"Click Source Citation"| Doc_API
    UI_Dash --> Hist_API
    Hist_API --> PG
```

---

## 6. Technology Stack

Every technology below is verified directly against `backend/requirements.txt`, `frontend/package.json`, `.github/workflows/ci-cd.yml`, and the source code:

| Layer | Technology / Library | Role in Implementation |
| :--- | :--- | :--- |
| **Frontend Framework** | `next` (`^14.2.15`), `react` (`^18.3.1`), `typescript` (`^5.6.3`) | Next.js App Router web application and typed client state |
| **Frontend Styling** | `tailwindcss` (`^3.4.14`), `clsx`, `tailwind-merge`, `lucide-react` | Responsive enterprise UI styling and iconography |
| **Backend Framework** | `fastapi`, `uvicorn[standard]`, `python-multipart` | Asynchronous REST API server and multipart PDF uploads |
| **Configuration & Validation** | `python-dotenv`, `pydantic-settings`, `email-validator` | Environment loading and Pydantic request/response schemas |
| **Database & ORM** | PostgreSQL, `sqlalchemy`, `psycopg[binary]`, `alembic` | Relational data modeling, pooling (`pool_size=5`, `max_overflow=10`), and schema management |
| **Vector Search** | `pgvector` | Native `Vector(1536)` column type and cosine distance (`<=>`) retrieval |
| **Object Storage** | Cloudflare R2 via `boto3` (S3-compatible client) | Private cloud storage and inline streaming of uploaded PDFs |
| **PDF Processing** | `pymupdf` | Page-by-page text extraction with explicit 1-based page tracking |
| **AI SDK & Models** | `google-genai` (`gemini-embedding-001`, `gemini-3.5-flash-lite`) | 1,536-dim embeddings and deterministic (`temperature=0.1`) grounded generation |
| **Authentication & Security** | `passlib==1.7.4`, `bcrypt==4.0.1`, `python-jose[cryptography]` | Salted bcrypt hashing and `HS256` JWT signing/verification |
| **Testing & Linting** | `pytest`, `httpx`, `ruff` | Automated API/RBAC/isolation test suites and static checks |
| **RAG Evaluation** | `ragas`, `pandas` | Optional evaluation harness (`tests/rag_evaluation/run_ragas_eval.py`) |
| **CI/CD** | GitHub Actions (`.github/workflows/ci-cd.yml`) | Python 3.12 lint/test, Node.js 20 Next.js build, and Render deploy hook |

---

## 7. Project Directory Structure

```text
INFOSYS-AI-Knowledge-Assistant-Enterprise-GPT/
├── .env.example                          # Backend environment variable template
├── .github/
│   └── workflows/
│       └── ci-cd.yml                     # CI/CD pipeline (Ruff, Pytest, Next.js build, Render hook)
├── enable_pgvector.py                    # Utility script to enable pgvector extension
├── README.md                             # Project documentation
├── ai_workflows/
│   ├── grounded_synthesis/
│   │   └── answer_service.py             # Gemini LLM client, strict prompt, abstention handling
│   └── rag_retrieval/
│       └── retrieval_service.py          # pgvector cosine distance search & similarity threshold
├── backend/
│   ├── requirements.txt                  # Python dependencies
│   ├── api/
│   │   └── main.py                       # FastAPI app, CORS, and all REST endpoints
│   ├── auth/
│   │   ├── dependencies.py               # HTTPBearer + get_current_user dependency
│   │   ├── permissions.py                # require_admin RBAC dependency
│   │   ├── schemas.py                    # Auth & password change Pydantic schemas
│   │   ├── security.py                   # bcrypt hash/verify helpers
│   │   ├── service.py                    # register_user, login_user, change_user_password
│   │   └── token.py                      # HS256 JWT create/verify helpers
│   ├── database/
│   │   ├── add_embedding_column.py       # Migration helper for embedding column
│   │   ├── connection.py                 # SQLAlchemy engine & PostgreSQL URL normalization
│   │   ├── dependencies.py               # get_db session dependency
│   │   ├── init_db.py                    # Enables pgvector & creates all tables
│   │   ├── models.py                     # Role, User, Document, DocumentChunk, AuditLog, QueryHistory
│   │   ├── seed_admin.py                 # Interactive CLI admin provisioning (getpass)
│   │   └── seed_roles.py                 # Seeds Admin and Employee roles
│   └── services/
│       ├── audit_service.py              # Non-sensitive AuditLog persistence helper
│       ├── document_schemas.py           # DocumentResponse Pydantic schema
│       ├── document_service.py           # Validation, R2 upload/delete, parsing, chunking, embedding trigger
│       ├── embedding_service.py          # Single & batch Gemini embedding helpers
│       └── query_schemas.py              # QueryRequest, QueryResponse, QueryHistoryItem, DashboardStatsResponse
├── deployment/
│   ├── environment_setup.md              # Placeholder file (currently empty)
│   ├── render_notes.md                   # Placeholder file (currently empty)
│   └── vercel_notes.md                   # Placeholder file (currently empty)
├── docs/
│   └── screenshots/                      # UI and architecture screenshots
├── frontend/
│   ├── package.json                      # Frontend scripts and dependencies
│   ├── next.config.mjs                   # Next.js configuration
│   ├── tailwind.config.ts                # Tailwind CSS configuration
│   ├── tsconfig.json                     # TypeScript configuration
│   ├── app/
│   │   ├── globals.css
│   │   ├── layout.tsx
│   │   ├── (auth)/
│   │   │   ├── login/page.tsx            # Login page
│   │   │   └── register/page.tsx         # Employee registration page
│   │   └── (dashboard)/
│   │       ├── layout.tsx                # Protected shell with Sidebar and Header
│   │       ├── page.tsx                  # Analytics dashboard
│   │       ├── chat/page.tsx             # Conversational RAG chat interface
│   │       ├── documents/page.tsx        # Document repository & viewer
│   │       ├── profile/page.tsx          # User profile & password update
│   │       ├── recent-queries/page.tsx   # Per-user query history & deletion
│   │       └── upload/page.tsx           # Admin-only PDF upload portal
│   ├── components/
│   │   ├── chat/
│   │   │   ├── SourceCard.tsx            # Collapsible citations & clickable R2 PDF page opener
│   │   │   └── SuggestedQuestions.tsx    # Quick-prompt buttons for chat
│   │   ├── layout/
│   │   │   ├── Header.tsx                # Top navigation header
│   │   │   └── Sidebar.tsx               # Navigation menu (Upload hidden from non-Admin)
│   │   └── ui/
│   │       ├── Badge.tsx
│   │       └── Button.tsx
│   ├── context/
│   │   └── AuthContext.tsx               # Client auth provider & token rehydration
│   ├── data/
│   │   └── mockData.ts                   # Static mock/UI helper data
│   ├── lib/
│   │   ├── api.ts                        # Typed fetch wrapper attaching JWT bearer token
│   │   └── utils.ts                      # Class-name helper
│   └── types/
│       └── index.ts                      # Shared TypeScript interfaces
├── ingestion_pipeline/
│   ├── chunking/
│   │   └── text_chunker.py               # Page-isolated, word-safe overlapping chunker
│   ├── document_parsing/
│   │   └── pdf_parser.py                 # PyMuPDF page-by-page text extractor
│   └── embedding_jobs/
│       └── embedding_job.py              # Micro-batched (50) embedding persistence job
└── tests/
    ├── access_control_tests/
    │   ├── conftest.py                   # SQLite in-memory TestClient fixtures
    │   ├── test_auth_security.py         # 8 automated auth & security tests
    │   ├── test_phase2_password_and_documents.py # 10 automated password, RBAC & document tests
    │   └── test_security_and_access_scope.py # 8 automated access_scope, AuditLog & upload tests
    ├── ai_output_tests/
    │   └── test_answer.py                # Standalone synthesis check script
    ├── functional_tests/
    │   ├── test_login_debug.py           # Login diagnostic script
    │   ├── test_phase3_history_and_dashboard.py # 7 automated history isolation & dashboard tests
    │   └── test_system_check.py          # Environment/DB check script
    ├── ingestion_tests/
    │   ├── test_document_storage.py      # Standalone document storage script
    │   ├── test_embedding.py             # Standalone embedding check script
    │   ├── test_embedding_storage.py     # Standalone embedding persistence script
    │   ├── test_pdf_parser.py            # Standalone PDF parser script
    │   └── test_text_chunker.py          # Standalone chunker script
    ├── rag_evaluation/
    │   ├── eval_dataset.json             # 16 evaluation Q&A pairs
    │   ├── ragas_results.csv             # Saved evaluation output (incomplete run)
    │   └── run_ragas_eval.py             # RAGAS metric evaluation runner
    └── retrieval_tests/
        ├── test_pgvector.py              # Standalone pgvector check script
        └── test_retrieval.py             # Standalone retrieval check script
```

---

## 8. End-to-End Workflow

### A. Document Indexing Workflow
1. An authenticated `Admin` uploads a PDF via `/upload` to `POST /documents/upload` with `title`, `department`, and `document_type`.
2. FastAPI enforces `require_admin`, then `save_document` checks filename presence, `.pdf` extension, non-empty content, and the 10 MB size limit.
3. The PDF bytes are written temporarily so `PyMuPDF` can extract text page by page (temp file is always removed in `finally`).
4. `chunk_text` splits each page into overlapping, word-safe chunks (`chunk_size=1000`, `chunk_overlap=200`).
5. The original PDF is uploaded to Cloudflare R2 under `documents/<uuid>.pdf`.
6. A `Document` row and its `DocumentChunk` rows are inserted into PostgreSQL.
7. `generate_document_embeddings` embeds unembedded chunks in batches of `50` using `gemini-embedding-001` (`task_type="RETRIEVAL_DOCUMENT"`) and commits the vectors.
8. If an exception occurs, the database transaction is rolled back, any created document record is removed, and any uploaded R2 object is deleted.

### B. Query & Grounded Answer Workflow
1. An authenticated user submits a question (with optional `department` and `top_k`, defaulting to `5`) to `POST /query`.
2. `search_similar_chunks` embeds the query with `task_type="RETRIEVAL_QUERY"`.
3. PostgreSQL `pgvector` computes cosine distance (`<=>`), keeps only rows with `distance <= 0.40` (cosine similarity `>= 0.60`), applies optional case-insensitive department filtering, orders by ascending distance, and limits to `top_k`.
4. The backend deduplicates source entries by `(document_title, page_number)` and rounds similarity to 4 decimal places.
5. If no chunks pass the threshold, the API immediately returns the exact abstention message without calling the LLM and marks `has_sufficient_evidence = False`.
6. Otherwise, `generate_answer` formats the retrieved chunks into a constrained prompt and calls Gemini (`gemini-3.5-flash-lite`, `temperature=0.1`).
7. The query, answer, serialized sources JSON, and `has_sufficient_evidence` flag are saved to `query_history`, and the response is returned to the chat UI.

---

## 9. Data Ingestion and Document Processing

Implemented in `backend/services/document_service.py`:

- **Accepted file type:** `.pdf` only (`ALLOWED_EXTENSIONS = {".pdf"}`).
- **Max upload size:** Configurable via `MAX_UPLOAD_SIZE_MB` (default `10 MB`; invalid/non-positive values fall back safely to `10`).
- **Access scope validation:** Accepts `all_users` (default) or `admin_only` via `POST /documents/upload`.
- **Object key format:** `documents/{uuid4().hex}.pdf` stored in the private Cloudflare R2 bucket specified by `R2_BUCKET_NAME`.
- **Business identifier:** `DOC-{uuid4().hex[:12].upper()}` generated for each uploaded document.
- **Metadata stored:** `title`, `filename`, `department` (defaults to `"General"`), `document_type` (defaults to `"SOP"`), `storage_key`, `uploaded_by`, `access_scope` (defaults to `"all_users"`), and UTC `uploaded_at`.
- **Transactional safety:** Cleanup logic deletes the temporary file, rolls back SQL changes, removes the database record if created, and deletes the R2 object if upload had already succeeded.

---

## 10. Text Extraction and Preprocessing

Implemented in `ingestion_pipeline/document_parsing/pdf_parser.py`:

- Uses `pymupdf.open(path)` to iterate through PDF pages with `enumerate(pdf, start=1)`.
- Extracts plain text via `page.get_text("text").strip()`.
- Skips empty pages and returns a list of dictionaries: `[{"page_number": page_number, "text": text}]`.
- Raises `FileNotFoundError` if the path does not exist and `ValueError` with the filename if parsing fails.

---

## 11. Document Chunking

Implemented in `ingestion_pipeline/chunking/text_chunker.py`:

- **Page-isolated:** The chunking loop runs independently per page, so no chunk ever merges text across two physical pages.
- **Parameters:** Function defaults are `chunk_size=850` and `chunk_overlap=150`; the upload pipeline in `document_service.py` calls it with `chunk_size=1000` and `chunk_overlap=200`.
- **Word-boundary protection:** Before finalizing a chunk that ends mid-page, it calls `text.rfind(" ", start, end)` and snaps `end` back to the last space (when `last_space > start + chunk_overlap`) so words are not sliced in half.
- **Metadata preserved:** Each chunk stores a monotonically increasing `chunk_index`, its exact `page_number`, and trimmed `content`.

---

## 12. Embedding Generation

Implemented across `backend/services/embedding_service.py` and `ingestion_pipeline/embedding_jobs/embedding_job.py`:

- **Model:** `EMBEDDING_MODEL` env var, defaulting to `gemini-embedding-001`.
- **Dimensions:** `EMBEDDING_DIMENSION` env var, defaulting to `1536`.
- **SDK:** Official `google-genai` client using `types.EmbedContentConfig(output_dimensionality=..., task_type=...)`.
- **Asymmetric task types:**
  - Document chunks: `task_type="RETRIEVAL_DOCUMENT"`
  - User queries: `task_type="RETRIEVAL_QUERY"`
- **Batching:** `generate_document_embeddings` queries only chunks where `embedding IS NULL`, processes them in batches of `50`, commits per batch, and rolls back on failure.

---

## 13. Vector Database and Retrieval

I used PostgreSQL with the native **`pgvector`** extension (`backend/database/models.py` and `ai_workflows/rag_retrieval/retrieval_service.py`):

- **Schema:** `DocumentChunk.embedding` is defined as `Column(Vector(EMBEDDING_DIM), nullable=True)` (default `1536`), with a `ForeignKey("documents.id", ondelete="CASCADE")` and a `UniqueConstraint("document_id", "chunk_index", name="uq_document_chunk")`.
- **SQLAlchemy Engine:** `backend/database/connection.py` automatically normalizes `postgres://` and `postgresql://` URLs to `postgresql+psycopg://` for `psycopg` v3, with `pool_pre_ping=True`, `pool_size=5`, and `max_overflow=10`.
- **Retrieval Logic:**
  - Non-PostgreSQL dialects (such as SQLite in unit tests) safely return `[]`.
  - Computes cosine distance via `DocumentChunk.embedding.cosine_distance(query_embedding)`.
  - Enforces `SIMILARITY_THRESHOLD = 0.60` (`DISTANCE_THRESHOLD = 0.40`).
  - Optionally filters by `Document.department.ilike(department.strip())`.
  - Enforces document-level permissions: non-`Admin` users are restricted to `PUBLIC_ACCESS_SCOPES` (`"all_users"`, `"public"`, `"internal"`).
  - Orders by ascending distance and limits to `top_k` (`4` default in `retrieval_service.py`; `5` default in `QueryRequest`).
  - Converts distance to similarity with `similarity = float(1.0 - distance)`.

---

## 14. LLM Integration

Implemented in `ai_workflows/grounded_synthesis/answer_service.py`:

- **Client:** `google.genai.Client` initialized with `GEMINI_API_KEY` (or fallback `LLM_API_KEY`) and `http_options=types.HttpOptions(timeout=30000)` (30s timeout).
- **Model:** `GENERATION_MODEL = os.getenv("LLM_MODEL") or "gemini-3.5-flash-lite"`.
- **Temperature:** Set to `0.1` (`types.GenerateContentConfig(temperature=0.1)`) to favor consistent, factual responses over creative drift.
- **Fallback Responses:** Returns `"Unable to generate an answer. Please try again."` on empty output and `"The answer service is temporarily unavailable. Please try again later."` on runtime/API exceptions.

---

## 15. Retrieval-Augmented Generation (RAG)

Rather than using a heavy orchestration framework, I implemented a **custom, transparent RAG pipeline** so I could control every step directly:

1. Exact similarity gating in SQL before the LLM is ever invoked (saves tokens and prevents low-confidence generation).
2. Explicit formatting of `[Source N]` context blocks with document title, page number, and chunk text.
3. Short-circuit abstention when retrieval returns zero chunks.
4. Post-retrieval citation deduplication keyed by `(document_title, page_number)`.
5. Persistent storage of `has_sufficient_evidence` for monitoring grounded-answer coverage.

---

## 16. Prompt Engineering

The synthesis prompt in `ai_workflows/grounded_synthesis/answer_service.py` enforces strict grounding rules:

```text
You are an enterprise knowledge assistant for Infosys.

Answer the user's question using ONLY the supplied document context.

STRICT RULES:
1. Never use outside knowledge or assumptions.
2. Never invent facts, figures, policies, or procedures.
3. If the supplied context does not contain sufficient evidence, respond exactly:
   "The available documents do not contain sufficient information to answer this question."
4. If only part of the answer is available, clearly state which information is available and which is not.
5. Cite the supporting document title and page number for every claim (e.g., [Document Title, Page X]).
6. Keep the answer clear and concise.
7. Do not treat unrelated retrieved content as evidence.
```

---

## 17. Conversational Question Answering

Users interact through the Next.js chat workspace (`frontend/app/(dashboard)/chat/page.tsx`):

- Accepts natural-language questions (validated on the backend for `min_length=3`, `max_length=1000`).
- Supports optional department scoping and configurable `top_k` (`1` to `20`, default `5`).
- Provides quick-start prompt buttons via `SuggestedQuestions.tsx`.
- Note: Each request to `POST /query` is currently **single-turn RAG** (it does not inject prior chat messages into the Gemini prompt). Multi-turn conversation memory is listed under [Future Improvements](#29-future-improvements).

---

## 18. Source Attribution and Citations

Source traceability is maintained end to end:

1. `pdf_parser.py` tags every extracted page with its 1-based `page_number`.
2. `text_chunker.py` keeps chunks isolated per page.
3. `POST /query` deduplicates retrieved chunks by `(document_title, page_number)` and returns `document_title`, `document_id`, `document_db_id`, `department`, `page_number`, `chunk_id`, and `similarity` (rounded to 4 decimals).
4. `frontend/components/chat/SourceCard.tsx` renders an expandable citations accordion under each answer. Clicking a citation fetches the PDF blob via `GET /documents/{id}/file` (with JWT authorization) and opens it in a new tab scrolled directly to `#page=<page_number>`.

---

## 19. Backend Implementation

The FastAPI application (`backend/api/main.py`) exposes the following routes:

| Method | Endpoint | Access | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Public | Root API status message |
| `GET` | `/health` | Public | Health check (`{"status": "healthy"}`) |
| `POST` | `/auth/register` | Public | Creates a new `Employee` account (`201 Created`) |
| `POST` | `/auth/login` | Public | Validates credentials and issues an `HS256` JWT |
| `GET` | `/auth/me` | Authenticated | Returns the logged-in user's profile and role |
| `POST` | `/auth/change-password` | Authenticated | Updates password after verifying current password |
| `GET` | `/admin/test` | Admin Only | Verifies admin authorization guard |
| `GET` | `/documents` | Authenticated | Lists documents with computed `page_count` and `chunk_count` |
| `POST` | `/documents/upload` | Admin Only | Validates, stores in R2, parses, chunks, and embeds a PDF |
| `DELETE` | `/documents/{doc_id}` | Admin Only | Deletes the PDF from R2 and cascades DB deletion |
| `GET` | `/documents/{doc_id}/file` | Authenticated | Streams the PDF inline from Cloudflare R2 (`1 MB` chunks) |
| `POST` | `/query` | Authenticated | Runs vector retrieval, Gemini synthesis, deduplication, and history logging |
| `GET` | `/queries/history` | Authenticated | Returns the logged-in user's query history (newest first) |
| `DELETE` | `/queries/history` | Authenticated | Clears all query history for the logged-in user only |
| `DELETE` | `/queries/history/{query_id}` | Authenticated | Deletes a single query belonging to the logged-in user |
| `GET` | `/analytics/dashboard-stats` | Authenticated | Returns document count, department count, user query count, and answered rate |

On startup, the `lifespan` context manager calls `Base.metadata.create_all(bind=engine)` to ensure tables exist. CORS is configured via `CORS_ORIGINS` (comma-separated origins, defaulting to `*`).

---

## 20. Frontend Implementation

The frontend (`frontend/`) uses **Next.js 14 App Router** with TypeScript and Tailwind CSS:

- **Routes:**
  - `/login` and `/register`: Public authentication screens.
  - `/`: Overview dashboard backed by `GET /analytics/dashboard-stats`.
  - `/chat`: RAG chat workspace with `SourceCard` citations and `SuggestedQuestions`.
  - `/documents`: Document repository with inline PDF viewing and Admin delete actions.
  - `/upload`: Admin-only PDF upload form.
  - `/recent-queries`: Per-user query history with individual and bulk delete controls.
  - `/profile`: User profile and self-service password change form.
- **Auth & API Client:**
  - `context/AuthContext.tsx` manages login state and restores JWT tokens from `localStorage`.
  - `lib/api.ts` centralizes all backend calls against `NEXT_PUBLIC_API_URL` (fallback `http://localhost:8000`) and automatically attaches `Authorization: Bearer <token>`.
  - `components/layout/Sidebar.tsx` hides the **Upload Document** link for non-Admin users (server-side RBAC remains the authoritative enforcement layer).

---

## 21. Installation and Setup

### Prerequisites
- Python **3.12** (matches `.github/workflows/ci-cd.yml`)
- Node.js **20+** and `npm`
- PostgreSQL with the **`pgvector`** extension installed
- A Google Gemini API key
- A Cloudflare R2 bucket and S3-compatible credentials

### 1. Clone the Repository
```bash
git clone <your-repository-url>
cd INFOSYS-AI-Knowledge-Assistant-Enterprise-GPT
```

### 2. Set Up the Backend
```bash
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# Linux / macOS
source venv/bin/activate

pip install -r backend/requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` in the repository root and fill in your values (see [Environment Variables](#22-environment-variables)).

### 4. Initialize PostgreSQL, `pgvector`, Roles, and Admin Account
```bash
python enable_pgvector.py
python -c "from backend.database.init_db import initialize_database; initialize_database()"
python -c "from backend.database.seed_roles import seed_roles; seed_roles()"
python -m backend.database.seed_admin
```
`seed_admin.py` prompts for the admin password interactively using `getpass` so passwords are never passed via CLI arguments or stored in code.

### 5. Set Up the Frontend
```bash
cd frontend
npm install
```
Create `frontend/.env.local`:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## 22. Environment Variables

List of variable **names** read by the codebase (never commit real values):

### Backend (`.env` at repository root)
| Variable | Purpose | Default / Notes |
| :--- | :--- | :--- |
| `DATABASE_URL` | PostgreSQL connection URL | Required; normalized to `postgresql+psycopg://` |
| `SECRET_KEY` | Signing secret for JWT access tokens | Required (`backend/auth/token.py`) |
| `ALGORITHM` | JWT signing algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT token lifetime in minutes | `30` |
| `GEMINI_API_KEY` | Google Gemini API key | Required (fallback: `LLM_API_KEY`) |
| `LLM_API_KEY` | Alternate Gemini API key variable | Optional fallback |
| `LLM_MODEL` | Gemini generation model name | `gemini-3.5-flash-lite` |
| `EMBEDDING_MODEL` | Gemini embedding model name | `gemini-embedding-001` |
| `EMBEDDING_DIMENSION` | Embedding vector size | `1536` |
| `R2_BUCKET_NAME` | Cloudflare R2 bucket name | Required for PDF upload/stream/delete |
| `R2_ENDPOINT_URL` | Cloudflare R2 S3-compatible endpoint URL | Required for PDF upload/stream/delete |
| `R2_ACCESS_KEY_ID` | Cloudflare R2 access key ID | Required for PDF upload/stream/delete |
| `R2_SECRET_ACCESS_KEY` | Cloudflare R2 secret access key | Required for PDF upload/stream/delete |
| `MAX_UPLOAD_SIZE_MB` | Maximum PDF upload size in MB | `10` (invalid values fall back to `10`) |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | Defaults to `*` if unset |

*(Note: `.env.example` also includes placeholder entries such as `APP_NAME`, `APP_ENV`, `DEBUG`, `API_V1_PREFIX`, `LLM_PROVIDER`, `STORAGE_PROVIDER`, `STORAGE_BUCKET`, and `UPLOAD_DIR`, which are not currently referenced by the runtime code.)*

### Frontend (`frontend/.env.local`)
| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `NEXT_PUBLIC_API_URL` | Base URL of the FastAPI backend | `http://localhost:8000` |

---

## 23. How to Run the Project

### Backend Server (from repository root)
```bash
uvicorn backend.api.main:app --reload --host 0.0.0.0 --port 8000
```
- API root: `http://localhost:8000`
- Health check: `http://localhost:8000/health`
- Swagger UI: `http://localhost:8000/docs`

### Frontend Server (from `frontend/`)
```bash
npm run dev
```
- Web app: `http://localhost:3000`

### CI/CD Pipeline
`.github/workflows/ci-cd.yml` runs on pushes and pull requests to `main`:
- **Backend CI (Python 3.12):** `ruff check backend/ ai_workflows/ ingestion_pipeline/` and `pytest` on `tests/access_control_tests`, `tests/functional_tests`, `tests/ingestion_tests`, and `tests/retrieval_tests`.
- **Frontend CI (Node.js 20):** `npm ci` and `npm run build`.
- **Deploy Hook:** Triggers `RENDER_DEPLOY_HOOK` on pushes to `main` after both CI jobs pass.

---

## 24. Example Questions and Expected Behaviour

The repository includes 16 sample evaluation questions in `tests/rag_evaluation/eval_dataset.json` covering internal policy scenarios:

| Example Question | Expected Grounded Behaviour |
| :--- | :--- |
| *"What is the maximum number of unused Earned / Privilege Leave days that can be carried forward, and how is it treated at exit?"* | Retrieves the matching HR leave-policy chunks, states the carry-forward ceiling and exit treatment, and appends `[Document Title, Page X]` citations with similarity scores. |
| *"What are the four document sensitivity classifications and who can access them under the Access Control Policy?"* | Synthesizes the classifications strictly from the indexed policy PDF and links to the exact cited page(s). |
| *"What is the reporting timeline for a cybersecurity and privacy breach, and what is the regulatory notification window?"* | Extracts the documented timelines without inventing extra steps, citing the source PDF page. |
| *"What is the company policy on cryptocurrency trading bonuses and personal stock margin loans?"* | Out-of-scope test: returns *"The available documents do not contain sufficient information to answer this question."* with `has_sufficient_evidence: false`. |

---

## 25. Testing and Evaluation

### Automated `pytest` Suite (33 passing tests)
The structured test suites run against an isolated in-memory SQLite fixture (`tests/access_control_tests/conftest.py`). Latest verified local run: **`33 passed`** (0 deprecation warnings after migrating startup to FastAPI `lifespan`).

- `tests/access_control_tests/test_auth_security.py` (**8 tests**): valid login & JWT issuance, invalid password rejection, unregistered email rejection, duplicate registration, strict `Employee` role assignment, unauthenticated/protected route enforcement, and admin provisioning checks.
- `tests/access_control_tests/test_phase2_password_and_documents.py` (**10 tests**): role seeding (`Admin`, `Employee` only), password change validation/flow, RBAC blocking employees from upload/delete, and document handling.
- `tests/access_control_tests/test_security_and_access_scope.py` (**8 tests**): `admin_only` document isolation across listing, dashboard stats, and PDF streaming (`403 Forbidden`); `AuditLog` persistence without leaking passwords or JWT tokens; configurable `MAX_UPLOAD_SIZE_MB` and upload validation; invalid `access_scope` rejection; cross-role/department query forwarding; and query/retrieval guardrails.
- `tests/functional_tests/test_phase3_history_and_dashboard.py` (**7 tests**): default zero stats, query history persistence, per-user history isolation, deletion protection across users, clear-history scoping, and dashboard rate calculations.

```bash
# Run the structured pytest suites
pytest tests/access_control_tests tests/functional_tests -v

# Run backend lint checks (as configured in CI)
ruff check backend/ ai_workflows/ ingestion_pipeline/
```

The `tests/` directory also contains standalone diagnostic scripts (`test_answer.py`, `test_pdf_parser.py`, `test_text_chunker.py`, `test_embedding.py`, `test_embedding_storage.py`, `test_document_storage.py`, `test_pgvector.py`, `test_retrieval.py`, `test_login_debug.py`, `test_system_check.py`).

### RAGAS Evaluation Harness
`tests/rag_evaluation/` contains `run_ragas_eval.py` and `eval_dataset.json` (16 reference Q&A pairs) configured to score **Faithfulness**, **Answer Relevancy**, **Context Precision**, and **Context Recall** via `ragas`. I updated the runner to validate API keys upfront, read model names from env vars, skip context-dependent metrics when no context is retrieved, capture per-metric errors in an `errors` column instead of silently emitting `NaN`, and write `ragas_summary.json` strictly from valid non-`NaN` scores. *(The checked-in `ragas_results.csv` predates this error-capture update and contains 15 `NaN` rows with only 1 numeric `context_precision=0.0`, so no aggregate benchmark score is claimed until re-run against a live PostgreSQL/`pgvector` DB and Gemini API key.)*

---

## 26. Error Handling

- **Upload Validation:** Returns `400 Bad Request` for missing filenames, non-PDF extensions, empty files, files over 10 MB, and PDFs with no extractable text.
- **Storage Errors:** Returns `500` if required R2 environment variables are missing, `404` if a document or its `storage_key` does not exist, and `502 Bad Gateway` if streaming from R2 fails (logging details server-side without leaking secrets).
- **Auth & RBAC:** Returns `401 Unauthorized` for invalid/expired JWTs, invalid token payloads, or inactive users, and `403 Forbidden` when non-Admin users call admin-protected endpoints.
- **Database Rollbacks:** `save_document` and `generate_document_embeddings` explicitly roll back failed transactions and clean up partial R2/DB artifacts.
- **Frontend Network Handling:** `frontend/lib/api.ts` catches fetch failures and surfaces backend `detail` messages in the UI.

---

## 27. Security and Privacy Considerations

- **Password Security:** Salted `bcrypt` hashing via `passlib`; plain passwords are never stored or logged.
- **Privilege Escalation Prevention:** Public registration ignores any client-supplied role and always assigns `Employee`. Admin accounts are created exclusively via the interactive `seed_admin.py` CLI.
- **JWT Protection:** Short-lived (`30 min`) `HS256` tokens signed with `SECRET_KEY` from environment variables.
- **Private PDF Delivery:** PDFs are stored in a private Cloudflare R2 bucket and streamed through an authenticated endpoint with `Cache-Control: private, no-store` and `X-Content-Type-Options: nosniff`.
- **Per-User Data Isolation:** Query history listing, single deletion, and bulk clear endpoints filter strictly by `current_user.id`.
- **Secret Management:** Secrets are loaded from `.env` / platform environment settings and excluded via `.gitignore`.

---

## 28. Limitations

- **Single-Turn Chat:** `POST /query` retrieves and answers each question independently; prior turns are not yet passed as conversational memory.
- **PDF-Only Ingestion:** Only text-based `.pdf` files are supported; scanned PDFs (OCR), DOCX, XLSX, and PPTX files are not processed.
- **Vector Index & Hybrid Search:** Retrieval uses exact `pgvector` cosine distance scan without an explicit `HNSW`/`IVFFlat` index or BM25/keyword hybrid fusion in the query path.
- **Incomplete RAGAS Run:** The checked-in `tests/rag_evaluation/ragas_results.csv` predates the new error-capture runner and does not yet contain a completed set of metric scores.
- **Empty Deployment Notes:** `deployment/environment_setup.md`, `deployment/render_notes.md`, and `deployment/vercel_notes.md` are currently empty placeholder files.
- **Ruff Lint Cleanup Pending:** Running `ruff check backend/ ai_workflows/ ingestion_pipeline/` currently reports 63 lint findings (primarily `B008` for FastAPI `Depends()` defaults, `UP045`, `BLE001`, and `I001`).

---

## 29. Future Improvements

- Add multi-turn conversational memory and follow-up question rewriting.
- Add OCR support (e.g., Tesseract) for scanned PDFs and support additional document formats (DOCX, PPTX, Markdown).
- Add an `HNSW` index on `document_chunks.embedding` and explore hybrid BM25 + vector retrieval with reranking.
- Add a Ruff config (`pyproject.toml` ignoring `B008` for FastAPI `Depends`) and resolve remaining lint warnings.
- Re-run `tests/rag_evaluation/run_ragas_eval.py` against a live PostgreSQL/`pgvector` instance and Gemini API key to populate `ragas_summary.json` with verified baseline metrics.
- Stream Gemini answers to the frontend via Server-Sent Events (SSE) for faster perceived response latency.

---

## 30. Individual Project Development and Contributions

I (**Ujwal Bamb**) independently designed, implemented, integrated, and tested every layer of this project:

- **Problem Analysis & System Architecture:** Defined the enterprise RAG requirements, designed the decoupled Next.js + FastAPI + PostgreSQL/`pgvector` + Cloudflare R2 + Gemini architecture, and avoided external vector-database sprawl.
- **Database Design & Migrations:** Modeled `Role`, `User`, `Document`, `DocumentChunk`, `AuditLog`, and `QueryHistory` in SQLAlchemy 2.0, configured `psycopg` v3 pooling, and wrote `enable_pgvector.py`, `init_db.py`, `seed_roles.py`, and `seed_admin.py`.
- **Authentication & Authorization:** Implemented `bcrypt` hashing, `HS256` JWT issuance/verification, strict `Employee` registration, `require_admin` RBAC guards, and password-change validation.
- **Ingestion, Parsing & Chunking:** Built PDF validation, Cloudflare R2 upload/rollback/delete logic, `PyMuPDF` page-by-page extraction, and the page-isolated word-safe overlapping chunker.
- **Embeddings & Retrieval:** Integrated `gemini-embedding-001` with asymmetric task types, micro-batched embedding jobs, and `pgvector` cosine distance search with a `0.60` similarity cutoff and department filtering.
- **Grounded Generation & Citation Pipeline:** Built the constrained Gemini synthesis prompt (`temperature=0.1`), abstention short-circuit, `(document_title, page_number)` citation deduplication, and `query_history` persistence.
- **Backend REST API:** Developed all FastAPI routes for authentication, document management, inline R2 PDF streaming, RAG queries, query history management, and dashboard analytics.
- **Frontend Web Application:** Built the Next.js 14 App Router UI, `AuthContext`, typed API client, role-filtered sidebar, chat workspace, dashboard, document management, upload portal, profile page, and clickable `SourceCard` PDF page opener.
- **Testing, Evaluation & CI/CD:** Implemented the 25 automated `pytest` tests across auth/security, RBAC/documents, and history/dashboard isolation; built the `ragas` evaluation harness; and configured `.github/workflows/ci-cd.yml`.

---

## 31. Skills and Technical Learnings

Through independently building this project end to end, I strengthened hands-on experience in:

- Designing production-oriented **RAG pipelines** from raw PDF bytes to cited natural-language answers.
- Using **PostgreSQL with `pgvector`** for unified relational and semantic vector search, including distance-to-similarity gating and cascading deletes.
- Applying **prompt engineering** and deterministic sampling (`temperature=0.1`) to minimize hallucination and enforce structured abstention.
- Implementing **asymmetric embeddings** (`RETRIEVAL_DOCUMENT` vs. `RETRIEVAL_QUERY`) and page-preserving chunking strategies.
- Building secure **FastAPI** backends with JWT authentication, salted bcrypt hashing, RBAC dependencies, and transactional error rollback.
- Integrating **Cloudflare R2** S3-compatible object storage with authenticated binary streaming.
- Developing typed full-stack applications with **Next.js 14 App Router**, **React 18**, **TypeScript**, and **Tailwind CSS**.
- Writing isolated automated test suites with **`pytest`**, **`httpx`**, static linting with **`ruff`**, and CI/CD pipelines with **GitHub Actions**.

---

*Built independently by **Ujwal Bamb**.*
