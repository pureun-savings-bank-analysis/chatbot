import time
from pathlib import Path

import pandas as pd

from src.hybrid_retriever import HybridRetriever
from src.supabase_search import search_supabase, get_model


# 1. 기본 설정

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

EVAL_PATH = (
    DATA_DIR / "independent_evaluation_queries.csv"
)

TOP_K = 5


# 2. 평가 데이터 및 검색 객체 준비

df_eval = pd.read_csv(
    EVAL_PATH, encoding="utf-8-sig"
)

retriever = HybridRetriever()

# 최초 모델 로딩 시간은 검색 시간에서 제외
get_model()

available_ids = set(retriever.bm25.df["doc_id"])

# 정답 문서 존재 여부 확인
missing_ids = sorted({
    doc_id.strip()
    for value in df_eval["relevant_doc_ids"].dropna()
    for doc_id in str(value).split(";")
    if doc_id.strip()
    and doc_id.strip() not in available_ids
})

if missing_ids:
    raise ValueError(f"누락된 정답 doc_id: {missing_ids}")

if df_eval["relevant_doc_ids"].fillna("").str.strip().eq("").any():
    raise ValueError("정답이 없는 평가 질문 존재")


# 3. 검색 방식 정의

def search_bm25(query):
    return retriever.bm25.search(
        query, top_k=TOP_K
    )["doc_id"].tolist()


def search_vector(query):
    return [
        row["doc_id"]
        for row in search_supabase(query, top_k=TOP_K)
    ]


def search_hybrid(query):
    return retriever.search(
        query, top_k=TOP_K
    )["doc_id"].tolist()


methods = {
    "BM25": search_bm25,
    "Vector": search_vector,
    "Hybrid": search_hybrid
}


# 4. 평가 지표 계산

def calculate_metrics(retrieved_ids, relevant_ids):

    hit1 = int(
        bool(retrieved_ids)
        and retrieved_ids[0] in relevant_ids
    )

    hit5 = int(
        any(doc_id in relevant_ids
            for doc_id in retrieved_ids[:5])
    )

    mrr = next(
        (
            1 / rank
            for rank, doc_id in enumerate(
                retrieved_ids[:5], start=1
            )
            if doc_id in relevant_ids
        ),
        0
    )

    return hit1, hit5, mrr


# 5. 검색 방식별 사전 실행

for search_func in methods.values():
    search_func("BIS 자기자본비율이 뭐야?")


# 6. 질문별 성능 평가

results = []

for _, row in df_eval.iterrows():

    query = row["query"]

    relevant_ids = {
        doc_id.strip()
        for doc_id in str(
            row["relevant_doc_ids"]
        ).split(";")
        if doc_id.strip()
    }

    for method, search_func in methods.items():

        start = time.perf_counter()

        retrieved_ids = search_func(query)

        elapsed = time.perf_counter() - start

        hit1, hit5, mrr = calculate_metrics(
            retrieved_ids, relevant_ids
        )

        results.append({
            "method": method,
            "query": query,
            "relevant_terms": row["relevant_terms"],
            "relevant_doc_ids": ";".join(
                sorted(relevant_ids)
            ),
            "retrieved_doc_ids": ";".join(
                retrieved_ids
            ),
            "Hit@1": hit1,
            "Hit@5": hit5,
            "MRR@5": mrr,
            "search_time": elapsed
        })


# 7. 전체 성능 비교

df_results = pd.DataFrame(results)

summary = (
    df_results.groupby("method")[
        ["Hit@1", "Hit@5", "MRR@5", "search_time"]
    ]
    .mean()
    .reindex(["BM25", "Vector", "Hybrid"])
)

print("\n[검색 성능 비교]")
print("평가 질문 수:", len(df_eval))
print(summary.round(4).to_string())


# 8. 결과 저장

df_results.to_csv(
    DATA_DIR / "independent_evaluation_details.csv",
    index=False,
    encoding="utf-8-sig"
)

summary.to_csv(
    DATA_DIR / "independent_evaluation_summary.csv",
    encoding="utf-8-sig"
)

print("\n평가 결과 저장 완료")