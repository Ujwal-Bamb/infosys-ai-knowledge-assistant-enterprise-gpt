import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from dotenv import load_dotenv
from google import genai
from ragas.embeddings import GoogleEmbeddings
from ragas.llms import llm_factory
from ragas.metrics.collections import (
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT_DIR))
load_dotenv(ROOT_DIR / ".env")

from ai_workflows.grounded_synthesis.answer_service import generate_answer
from ai_workflows.rag_retrieval.retrieval_service import search_similar_chunks
from backend.database.connection import SessionLocal


async def _safe_score(
    metric_name: str,
    coro,
    errors: list[str],
) -> Optional[float]:
    """Execute a RAGAS metric coroutine and return a numeric score or None on failure."""
    try:
        result = await coro
        value = getattr(result, "value", result)
        if value is None:
            errors.append(f"{metric_name}: returned None")
            return None
        numeric = float(value)
        if pd.isna(numeric):
            errors.append(f"{metric_name}: returned NaN")
            return None
        return numeric
    except Exception as exc:
        errors.append(f"{metric_name}: {type(exc).__name__}: {exc}")
        return None


def _summarize_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute averages strictly from valid non-NaN metric values."""
    summary: dict[str, Any] = {"total_cases": int(len(df)), "metrics": {}}
    for col in ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]:
        if col not in df.columns:
            continue
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        summary["metrics"][col] = {
            "valid_count": int(series.shape[0]),
            "mean": round(float(series.mean()), 4) if not series.empty else None,
        }
    return summary


async def evaluate_all():
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY or GOOGLE_API_KEY is required for RAGAS evaluation")

    eval_llm_model = os.getenv("LLM_MODEL") or "gemini-3.5-flash-lite"
    eval_embedding_model = os.getenv("EMBEDDING_MODEL") or "gemini-embedding-001"

    client = genai.Client(api_key=api_key)

    judge_llm = llm_factory(eval_llm_model, provider="google", client=client, temperature=0)
    judge_emb = GoogleEmbeddings(model=eval_embedding_model, client=client)

    f_metric = Faithfulness(llm=judge_llm)
    r_metric = AnswerRelevancy(llm=judge_llm, embeddings=judge_emb)
    p_metric = ContextPrecision(llm=judge_llm)
    c_metric = ContextRecall(llm=judge_llm)

    dataset_path = Path(__file__).parent / "eval_dataset.json"
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    if not cases:
        raise ValueError(f"Evaluation dataset is empty: {dataset_path}")

    rows = []
    with SessionLocal() as db:
        for idx, case in enumerate(cases, start=1):
            query = case["user_input"]
            ref = case["reference"]
            errors: list[str] = []

            chunks = search_similar_chunks(db, query, top_k=5, user_role="Admin")
            ans = generate_answer(query, chunks)
            ctx = [c.get("content") or c.get("text") or str(c) for c in chunks]

            if ctx:
                f_score = await _safe_score(
                    "faithfulness",
                    f_metric.ascore(user_input=query, response=ans, retrieved_contexts=ctx),
                    errors,
                )
                p_score = await _safe_score(
                    "context_precision",
                    p_metric.ascore(user_input=query, reference=ref, retrieved_contexts=ctx),
                    errors,
                )
                c_score = await _safe_score(
                    "context_recall",
                    c_metric.ascore(user_input=query, reference=ref, retrieved_contexts=ctx),
                    errors,
                )
            else:
                f_score = None
                p_score = None
                c_score = None
                errors.append("no_retrieved_contexts: skipped context-dependent metrics")

            r_score = await _safe_score(
                "answer_relevancy",
                r_metric.ascore(user_input=query, response=ans),
                errors,
            )

            print(
                f"[{idx}/{len(cases)}] f={f_score} r={r_score} "
                f"p={p_score} c={c_score} errors={len(errors)}"
            )

            rows.append({
                "user_input": query,
                "reference": ref,
                "response": ans,
                "retrieved_contexts": json.dumps(ctx, ensure_ascii=False),
                "faithfulness": f_score,
                "answer_relevancy": r_score,
                "context_precision": p_score,
                "context_recall": c_score,
                "errors": " | ".join(errors) if errors else "",
            })

    out_csv = Path(__file__).parent / "ragas_results.csv"
    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)

    summary = _summarize_metrics(df)
    summary["llm_model"] = eval_llm_model
    summary["embedding_model"] = eval_embedding_model
    out_summary = Path(__file__).parent / "ragas_summary.json"
    out_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n--- RAGAS EVALUATION SUMMARY ---")
    print(json.dumps(summary, indent=2))
    print("Saved:", out_csv)
    print("Saved:", out_summary)


if __name__ == "__main__":
    asyncio.run(evaluate_all())
