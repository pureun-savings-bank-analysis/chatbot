
from sentence_transformers import SentenceTransformer
from pathlib import Path
import numpy as np
import pickle


# 1. 경로 및 모델 설정
BASE_DIR = Path(__file__).resolve().parent.parent
VECTOR_DIR = BASE_DIR / "vector_store"

MODEL_NAME = "intfloat/multilingual-e5-small"


# 2. 벡터 저장소 및 모델을 한 번만 로딩
def load_vector_store():

    embeddings = np.load(VECTOR_DIR / "embeddings.npy")

    with open(VECTOR_DIR / "documents.pkl", "rb") as f:
        documents = pickle.load(f)

    return documents, embeddings


documents, embeddings = load_vector_store()
model = SentenceTransformer(MODEL_NAME)


# 3. Dense Vector Search
def search_documents(query, top_k=5):

    # E5 모델의 질문 입력에는 query: 접두어 사용
    query_text = f"query: {query}"

    query_embedding = model.encode(
        query_text,
        normalize_embeddings=True
    )

    # 정규화된 벡터이므로 내적 = 코사인 유사도
    scores = np.dot(embeddings, query_embedding)

    # 상위 문서 추출
    top_indices = np.argsort(scores)[::-1][:top_k]

    results = []

    for idx in top_indices:

        doc = documents[idx]

        results.append({
            "term": doc.page_content.split("\n")[0].replace("용어: ", ""),
            "score": float(scores[idx]),
            "definition": doc.page_content,
            "source": doc.metadata["source"],
            "doc_id": doc.metadata["doc_id"]
        })

    return results


# 4. 검색 테스트
if __name__ == "__main__":

    test_queries = [
        "은행이 대출금을 회수하지 못하는 정도를 나타내는 지표는?",
        "대출금 중 상환기일이 지나도록 갚지 않은 금액의 비율은?",
        "은행의 부실대출 수준을 측정하는 지표는?",
        "은행의 대출채권 건전성을 평가하는 지표는?",
        "저축은행의 자본적정성을 평가하는 지표는?",
    ]

    for query in test_queries:

        results = search_documents(query, top_k=5)

        print("\n" + "=" * 60)
        print("검색 질문:", query)
        print("=" * 60)

        for rank, result in enumerate(results, start=1):

            print(
                f"{rank}위 | "
                f"{result['term']} | "
                f"유사도: {result['score']:.4f} | "
                f"출처: {result['source']} | "
                f"문서 ID: {result['doc_id']}"
            )
