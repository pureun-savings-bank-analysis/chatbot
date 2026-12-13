from functools import lru_cache

import pandas as pd

from chatbot_core.hybrid_retriever import HybridRetriever


# 검색 객체 최초 한 번만 생성
@lru_cache(maxsize=1)
def get_retriever():
    return HybridRetriever()


# LLM 연동용 검색 함수
def retrieve(query, top_k=5):

    if not isinstance(query, str) or not query.strip():
        return []

    if not 1 <= top_k <= 5:
        raise ValueError("top_k는 1~5 사이여야 합니다.")

    retriever = get_retriever()

    results = retriever.search(
        query, top_k=top_k
    )

    results = results.astype(object).where(
        pd.notna(results), None
    )

    return results.to_dict(orient="records")


# LLM에 전달할 Context 구성
def build_context(results):

    contexts = []

    for doc in results:

        contexts.append(
            f"[문서 {doc['rank']}]\n"
            f"문서 ID: {doc['doc_id']}\n"
            f"용어: {doc['term']}\n"
            f"정의: {doc['definition']}\n"
            f"출처: {doc['source']}"
        )

    return "\n\n".join(contexts)


# 독립 실행 테스트
if __name__ == "__main__":

    query = "NIM의 뜻이 뭐야?"

    results = retrieve(query)

    print("[검색 문서 수]", len(results))
    print("\n[LLM 전달용 Context]")
    print(build_context(results))
