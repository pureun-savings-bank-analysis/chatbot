import pandas as pd

from chatbot_core.query_expansion import expand_query
from chatbot_core.bm25_retriever import BM25Retriever
from chatbot_core.supabase_search import search_supabase


# 1. 기본 설정

RRF_K = 60
CANDIDATE_K = 10
TOP_K = 5

BM25_WEIGHT = 0.4
VECTOR_WEIGHT = 0.6


# 2. 하이브리드 검색 클래스

class HybridRetriever:

    def __init__(self):
        self.bm25 = BM25Retriever(use_supabase=True)

    # 2-1. Weighted RRF 순위 결합
    def search(self, query, top_k=TOP_K,
               candidate_k=CANDIDATE_K, rrf_k=RRF_K):

                # 질의 확장
        expanded_query = expand_query(query)

        # BM25 검색
        bm25_results = self.bm25.search(
            expanded_query, top_k=candidate_k
        )

        # Vector 검색
        vector_results = search_supabase(
            expanded_query, top_k=candidate_k
        )

        scores = {}

        # BM25 순위 및 가중치 반영
        for rank, doc_id in enumerate(
            bm25_results["doc_id"], start=1
        ):
            scores[doc_id] = {
                "rrf_score": BM25_WEIGHT / (rrf_k + rank),
                "bm25_rank": rank,
                "vector_rank": None
            }

        # Vector 순위 및 가중치 반영
        seen = set()

        for rank, result in enumerate(
            vector_results, start=1
        ):
            doc_id = result["doc_id"]

            if doc_id in seen:
                continue

            seen.add(doc_id)

            if doc_id not in scores:
                scores[doc_id] = {
                    "rrf_score": 0,
                    "bm25_rank": None,
                    "vector_rank": None
                }

            scores[doc_id]["rrf_score"] += (
                VECTOR_WEIGHT / (rrf_k + rank)
            )

            scores[doc_id]["vector_rank"] = rank

        # RRF 점수 기준 정렬
        ranked = sorted(
            scores.items(),
            key=lambda x: (-x[1]["rrf_score"], x[0])
        )[:max(0, top_k)]

        # doc_id 기준 원문 매핑
        doc_map = self.bm25.df.set_index("doc_id")

        results = []

        for rank, (doc_id, info) in enumerate(
            ranked, start=1
        ):
            doc = doc_map.loc[doc_id]

            results.append({
                "rank": rank,
                "doc_id": doc_id,
                "term": doc["term"],
                "definition": doc["definition"],
                "source": doc["source"],
                "indicator_category": doc[
                    "indicator_category"
                ],
                "bm25_rank": info["bm25_rank"],
                "vector_rank": info["vector_rank"],
                "rrf_score": info["rrf_score"]
            })

        return pd.DataFrame(
            results,
            columns=[
                "rank", "doc_id", "term",
                "definition", "source",
                "indicator_category",
                "bm25_rank", "vector_rank",
                "rrf_score"
            ]
        )


# 3. 독립 실행 테스트

if __name__ == "__main__":

    retriever = HybridRetriever()

    results = retriever.search(
        "BIS 자기자본비율이 뭐야?"
    )

    print("\n[Weighted Hybrid 검색 결과]")

    print(
        results[
            [
                "rank", "doc_id", "term",
                "bm25_rank", "vector_rank",
                "rrf_score"
            ]
        ].to_string(index=False)
    )
