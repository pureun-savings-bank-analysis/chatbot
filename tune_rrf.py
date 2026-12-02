from itertools import product
from pathlib import Path

import pandas as pd

from src.bm25_retriever import BM25Retriever
from src.supabase_search import search_supabase, get_model


# 1. 기본 설정

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

EVAL_PATH = (
    DATA_DIR / "financial_indicator_evaluation_queries.csv"
)

RRF_K_LIST = [10, 30, 60]
CANDIDATE_K_LIST = [5, 10, 20]
BM25_WEIGHTS = [0.3, 0.4, 0.5, 0.6, 0.7]

TOP_K = 5
MAX_CANDIDATES = 20


# 2. 평가 데이터 및 검색 객체 준비

df_eval = pd.read_csv(
    EVAL_PATH, encoding="utf-8-sig"
)

bm25 = BM25Retriever(use_supabase=True)
get_model()


# 3. 검색 결과 사전 저장

cached_results = []

for i, row in enumerate(
    df_eval.itertuples(index=False), start=1
):

    relevant_ids = {
        x.strip()
        for x in str(row.relevant_doc_ids).split(";")
        if x.strip()
    }

    bm25_ids = bm25.search(
        row.query, top_k=MAX_CANDIDATES
    )["doc_id"].tolist()

    vector_ids = [
        result["doc_id"]
        for result in search_supabase(
            row.query, top_k=MAX_CANDIDATES
        )
    ]

    cached_results.append({
        "query": row.query,
        "relevant_ids": relevant_ids,
        "bm25_ids": bm25_ids,
        "vector_ids": vector_ids
    })

    print(f"검색 결과 저장: {i}/{len(df_eval)}")


# 4. Weighted RRF 함수

def weighted_rrf(bm25_ids, vector_ids,
                 rrf_k, candidate_k, bm25_weight):

    scores = {}
    vector_weight = 1 - bm25_weight

    for weight, ids in [
        (bm25_weight, bm25_ids),
        (vector_weight, vector_ids)
    ]:

        seen = set()

        for rank, doc_id in enumerate(
            ids[:candidate_k], start=1
        ):

            if doc_id in seen:
                continue

            seen.add(doc_id)

            scores[doc_id] = (
                scores.get(doc_id, 0)
                + weight / (rrf_k + rank)
            )

    ranked = sorted(
        scores.items(),
        key=lambda x: (-x[1], x[0])
    )

    return [doc_id for doc_id, _ in ranked[:TOP_K]]


# 5. 평가 지표 계산

def calculate_metrics(retrieved_ids, relevant_ids):

    hit1 = int(
        bool(retrieved_ids)
        and retrieved_ids[0] in relevant_ids
    )

    hit5 = int(
        any(x in relevant_ids for x in retrieved_ids)
    )

    mrr = next(
        (
            1 / rank
            for rank, doc_id in enumerate(
                retrieved_ids, start=1
            )
            if doc_id in relevant_ids
        ),
        0
    )

    return hit1, hit5, mrr


# 6. 파라미터 조합 실험

results = []

for rrf_k, candidate_k, weight in product(
    RRF_K_LIST,
    CANDIDATE_K_LIST,
    BM25_WEIGHTS
):

    metrics = []

    for row in cached_results:

        retrieved = weighted_rrf(
            row["bm25_ids"],
            row["vector_ids"],
            rrf_k,
            candidate_k,
            weight
        )

        metrics.append(
            calculate_metrics(
                retrieved, row["relevant_ids"]
            )
        )

    df_metrics = pd.DataFrame(
        metrics,
        columns=["Hit@1", "Hit@5", "MRR@5"]
    )

    results.append({
        "rrf_k": rrf_k,
        "candidate_k": candidate_k,
        "bm25_weight": weight,
        "vector_weight": round(1 - weight, 2),
        "Hit@1": df_metrics["Hit@1"].mean(),
        "Hit@5": df_metrics["Hit@5"].mean(),
        "MRR@5": df_metrics["MRR@5"].mean()
    })


# 7. 실험 결과 정렬

df_results = pd.DataFrame(results)

df_results = df_results.sort_values(
    ["Hit@5", "MRR@5", "Hit@1"],
    ascending=False
).reset_index(drop=True)


# 8. 결과 출력 및 저장

print("\n[RRF 파라미터 실험 결과 Top-10]")
print(df_results.head(10).round(4).to_string(index=False))

print("\n[기존 RRF 설정]")
print(
    df_results[
        (df_results["rrf_k"] == 60)
        & (df_results["candidate_k"] == 20)
        & (df_results["bm25_weight"] == 0.5)
    ].round(4).to_string(index=False)
)

df_results.to_csv(
    DATA_DIR / "rrf_tuning_results.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n전체 실험 조합:", len(df_results))
print("실험 결과 저장 완료")