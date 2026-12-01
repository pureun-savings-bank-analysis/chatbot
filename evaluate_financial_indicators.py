
import pandas as pd
import time
from pathlib import Path

from src.vector_search import search_documents, documents

# 경로 설정
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

EVAL_PATH = DATA_DIR / "financial_indicator_evaluation_queries.csv"
RESULT_PATH = DATA_DIR / "financial_indicator_dense_results.csv"

# 평가 데이터 불러오기
df_eval = pd.read_csv(EVAL_PATH, encoding="utf-8-sig")

# 실제 벡터 저장소에 존재하는 doc_id 확인
available_ids = {
    str(doc.metadata["doc_id"])
    for doc in documents
}

# 정답 doc_id 누락 여부 확인
missing_ids = sorted({
    doc_id.strip()
    for value in df_eval["relevant_doc_ids"].dropna()
    for doc_id in str(value).split(";")
    if doc_id.strip() not in available_ids
})

if missing_ids:
    raise ValueError(
        f"벡터 저장소에 존재하지 않는 정답 doc_id: {missing_ids}"
    )

results = []

# 질문별 검색 평가
for _, row in df_eval.iterrows():

    query = row["query"]

    relevant_ids = {
        doc_id.strip()
        for doc_id in str(row["relevant_doc_ids"]).split(";")
        if doc_id.strip()
    }

    start_time = time.perf_counter()
    retrieved = search_documents(query, top_k=5)
    search_time = time.perf_counter() - start_time

    retrieved_ids = [
        str(result["doc_id"])
        for result in retrieved
    ]

    retrieved_terms = [
        result["term"]
        for result in retrieved
    ]

    # Hit@5: 정답 문서가 상위 5개에 하나라도 포함되는가?
    hit = int(
        any(doc_id in relevant_ids for doc_id in retrieved_ids)
    )

    # MRR: 가장 먼저 검색된 정답 문서의 역순위
    reciprocal_rank = 0

    for rank, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in relevant_ids:
            reciprocal_rank = 1 / rank
            break

    results.append({
        "query": query,
        "relevant_terms": row["relevant_terms"],
        "relevant_doc_ids": ";".join(sorted(relevant_ids)),
        "retrieved_doc_ids": ";".join(retrieved_ids),
        "retrieved_terms": ";".join(retrieved_terms),
        "Hit@5": hit,
        "MRR": reciprocal_rank,
        "search_time": search_time
    })

# 결과 저장
df_results = pd.DataFrame(results)

df_results.to_csv(
    RESULT_PATH,
    index=False,
    encoding="utf-8-sig"
)

# 전체 평가 결과 출력
print("\n========== 금융용어 평가 결과 ==========")

print(
    df_results[
        ["relevant_terms", "query", "retrieved_terms", "Hit@5", "MRR"]
    ].to_string(index=False)
)

print("\n========== 전체 성능 지표 ==========")

print(f"평가 질문 수: {len(df_results)}")
print(f"Hit@5: {df_results['Hit@5'].mean():.4f}")
print(f"MRR: {df_results['MRR'].mean():.4f}")
print(f"평균 검색 시간: {df_results['search_time'].mean():.4f}초")

print(f"\n결과 저장 위치: {RESULT_PATH}")
