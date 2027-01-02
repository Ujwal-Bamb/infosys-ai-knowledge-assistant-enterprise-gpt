# Vercel Deployment Notes (Next.js 14 Frontend)

This document describes how to deploy and verify the **Next.js 14 frontend** (`frontend/`) on **Vercel** using settings verified from the repository.

> **Verification Status Notice**
> - **No `vercel.json` exists in this repository.**
> - A live production Vercel URL is **not stored in the repository**, and this guide does **not** claim that any live deployment is currently active or verified.
> - Vercel deployment intent is evidenced by comments in `.env.example` and `backend/api/main.py` referencing Vercel CORS origins, and by `frontend-ci` in `.github/workflows/ci-cd.yml` verifying `npm ci && npm run build` inside `frontend/`.
> - Any dashboard-only setting you must confirm directly is marked **"To verify in Vercel dashboard"**.

---

## 1. Importing the GitHub Repository into Vercel

1. Sign in to Vercel and click **Add New → Project**.
2. Import the GitHub repository:
   - Repository (verified `origin`): `https://github.com/Ujwal-Bamb/infosys-ai-knowledge-assistant-enterprise-gpt.git`
   - Production branch: `main` — **To verify in Vercel dashboard**

---

## 2. Root Directory, Framework Preset & Build Settings

Verified against `frontend/package.json`, `frontend/next.config.mjs`, and `.github/workflows/ci-cd.yml`:

| Vercel Setting | Value Based on Repository | Verification Status |
| :--- | :--- | :--- |
| **Root Directory** | `frontend` | **Required by repository layout** (To verify in Vercel dashboard) |
| **Framework Preset** | `Next.js` (uses `next ^14.2.15`, `react ^18.3.1`) | Verified in `frontend/package.json` (**To verify in Vercel dashboard**) |
| **Node.js Version** | `20.x` (matches `.github/workflows/ci-cd.yml`) | **To verify in Vercel dashboard** |
| **Install Command** | `npm ci` (or Vercel default `npm install`; `frontend/package-lock.json` is present) | Verified in `.github/workflows/ci-cd.yml` (**To verify in Vercel dashboard**) |
| **Build Command** | `npm run build` (`next build`) | Verified in `frontend/package.json` (**To verify in Vercel dashboard**) |
| **Output Directory** | Default (`.next` — managed automatically by Vercel's Next.js preset) | **To verify in Vercel dashboard** |

`frontend/next.config.mjs` currently contains only `{ reactStrictMode: true }` — no custom rewrites, image domains, or standalone output flags are configured.

---

## 3. Required Frontend Environment Variables

Source code scan of `frontend/` confirms **only one** environment variable is read:

| Variable | Required? | Default Fallback in Code | Where Read | Description |
| :--- | :--- | :--- | :--- | :--- |
| `NEXT_PUBLIC_API_URL` | **Yes (in production)** | `http://localhost:8000` | `frontend/lib/api.ts:2` | Public base URL of the deployed FastAPI backend on Render (no trailing slash). |

Example Vercel configuration (**Production** and **Preview** scopes):

```env
NEXT_PUBLIC_API_URL=https://YOUR_RENDER_BACKEND_SERVICE.onrender.com
```

> **Important Next.js Build-Time Rule:**
> Variables prefixed with `NEXT_PUBLIC_` are **inlined into the client-side JavaScript bundle at build time**. After adding or changing `NEXT_PUBLIC_API_URL` in Vercel, you **must trigger a new deployment (redeploy)** for the change to take effect.

---

## 4. Local vs. Production Environment Configuration

| Setting | Local Development | Production (Vercel) |
| :--- | :--- | :--- |
| **Where defined** | `frontend/.env.local` (gitignored) | Vercel Dashboard → Project → Settings → Environment Variables |
| **`NEXT_PUBLIC_API_URL`** | `http://localhost:8000` | `https://YOUR_RENDER_BACKEND_SERVICE.onrender.com` |
| **Matching Backend `CORS_ORIGINS`** | `http://localhost:3000` | `https://YOUR_VERCEL_APP.vercel.app` (exact origin, **no trailing slash**) |
| **How started** | `npm run dev` | Built by Vercel (`npm run build`) and served via Vercel Edge/Serverless |

> **Preview Deployments Note:** If you test Vercel Preview URLs (`https://<branch>-<project>.vercel.app`), either configure a matching backend origin in `CORS_ORIGINS` on Render or test authenticated API flows against your production domain.

---

## 5. Deploying & Verifying the Frontend

1. Configure `Root Directory = frontend` and set `NEXT_PUBLIC_API_URL`.
2. Deploy the project in Vercel (**To verify in Vercel dashboard**).
3. Record the assigned production URL (e.g., `https://<your-vercel-app>.vercel.app`).
4. **Update Render's `CORS_ORIGINS`** to include that exact Vercel origin (no trailing slash) and redeploy Render if changed.
5. Verify end-to-end in the browser:
   - Open `/login` and confirm sign-in succeeds (DevTools → Network shows request going to your **Render** URL, not `localhost:8000`).
   - Reload `/` (dashboard) to confirm `AuthContext` restores the session via `GET /auth/me` and loads live metrics from `GET /analytics/dashboard-stats`.
   - Open `/documents`, verify documents list properly, and click **View Preview** to confirm inline PDF streaming from R2 works.
   - Open `/chat`, ask a question against an indexed PDF, and click a cited source in `SourceCard` to verify the PDF opens in a new tab at `#page=<N>`.
   - Verify `/upload` is hidden in the sidebar for `Employee` accounts and visible for `Admin` accounts.

---

## 6. Troubleshooting API Connectivity, CORS & Build Failures

| Symptom / Error | Likely Cause | Fix |
| :--- | :--- | :--- |
| Browser tries calling `http://localhost:8000` in production | `NEXT_PUBLIC_API_URL` missing during Vercel build (fell back to default in `frontend/lib/api.ts`) | Set `NEXT_PUBLIC_API_URL` in Vercel for Production/Preview and **redeploy**. |
| `Unable to connect to backend server at https://...` | Render service asleep/down, wrong URL, trailing slash (`//auth/login`), or CORS failure | Open `https://<render-url>/health` directly; remove any trailing slash from `NEXT_PUBLIC_API_URL`; check Render `CORS_ORIGINS`. |
| Console error: `blocked by CORS policy` | Vercel origin does not exactly match an entry in Render's `CORS_ORIGINS` | Set `CORS_ORIGINS` on Render to exact `https://<your-vercel-app>.vercel.app` (no trailing slash, exact scheme `https://`). |
| `npm run build` fails on TypeScript or ESLint | Type mismatch or lint error (`typescript` strict mode is enabled in `frontend/tsconfig.json`) | Reproduce locally with `cd frontend && npm ci && npm run build`. |
| Vercel fails to find `package.json` | Root Directory not set to `frontend` | Set **Root Directory** to `frontend` in Vercel Project Settings. |
| PDF source citation tab blocked when clicking citation | Browser popup blocker | Allow pop-ups for the deployed Vercel site (`SourceCard.tsx` opens a blank tab before fetching the blob). |
| PDF upload reports success in UI even when backend fails | Known code caveat in `frontend/app/(dashboard)/upload/page.tsx`: `catch` displays a simulated success message; client also permits 50 MB while backend defaults to 10 MB | Inspect Network tab status for `POST /documents/upload` and backend logs. Fix recommended before production sign-off. |
| User logged out after 30 minutes | Backend `ACCESS_TOKEN_EXPIRE_MINUTES` defaults to `30` (no refresh tokens implemented) | Sign in again; `AuthContext` clears expired tokens automatically when `GET /auth/me` returns `401`. |

---

## 7. Security Recommendations

- **Never put secrets in `NEXT_PUBLIC_*` variables:** Everything prefixed with `NEXT_PUBLIC_` is exposed to every browser visitor. Only `NEXT_PUBLIC_API_URL` belongs in Vercel. Keep `SECRET_KEY`, `DATABASE_URL`, `GEMINI_API_KEY`, and all `R2_*` credentials **exclusively on Render**.
- **Verify exact HTTPS origins in backend CORS:** Use `https://` URLs without wildcards (`*`) in production on Render.
- **Note on JWT storage:** `frontend/lib/api.ts` stores the access token in `localStorage` (`infosys_access_token`). Avoid rendering untrusted raw HTML (XSS risk) and consider migrating to `HttpOnly; Secure; SameSite=Lax` cookies in a future hardening pass.
- **Server-side RBAC remains authoritative:** Hiding `/upload` in `Sidebar.tsx` is UX-only; backend `require_admin` and `access_scope` checks enforce authorization.
- **Fix the upload error handler before production rollout:** Remove the simulated-success `catch` fallback in `frontend/app/(dashboard)/upload/page.tsx`, align the client file-size limit with `MAX_UPLOAD_SIZE_MB`, and add an `access_scope` selector if admins need to upload `admin_only` PDFs from the UI.
- **Confirm environment scoping in Vercel:** Keep Production and Preview environment variables separated and do not commit `.env.local`.
