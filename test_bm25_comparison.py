import numpy as np
from src.bm25_retriever import BM25Retriever

# 기존 CSV 기반 BM25
csv_retriever = BM25Retriever(use_supabase=False)

# Supabase 기반 BM25
db_retriever = BM25Retriever(use_supabase=True)

queries = [
    "BIS 자기자본비율이 뭐야?",
    "위험가중자산이 뭐야?",
    "연체율의 의미는?",
    "ROA가 뭐야?",
    "순이자마진이 뭐야?",
    "고정이하여신비율이 뭐야?",
    "자금조달갭이란?",
    "유동성비율이 뭐야?",
    "예대율이란?",
    "손실위험도가중여신비율이 뭐야?"
]

# 전체 문서의 검색용 토큰 비교
print("전체 문서 ID 일치:",
      csv_retriever.df["doc_id"].equals(
          db_retriever.df["doc_id"]
      ))

print("전체 검색 토큰 일치:",
      csv_retriever.df["tokens"].equals(
          db_retriever.df["tokens"]
      ))

# 검색 결과 비교
print("\n[BM25 검색 결과 비교]")

matched = 0

for query in queries:
    a = csv_retriever.search(query)
    b = db_retriever.search(query)

    same_rank = a["doc_id"].tolist() == b["doc_id"].tolist()

    same_score = (
        len(a) == len(b)
        and np.allclose(
            a["score"], b["score"],
            rtol=1e-9, atol=1e-9
        )
    )

    matched += int(same_rank and same_score)

    print(f"{query} | 순위: {same_rank} | 점수: {same_score}")

print(f"\n최종 일치: {matched}/{len(queries)}")