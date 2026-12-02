
from sentence_transformers import SentenceTransformer
from document_loader import load_documents
from pathlib import Path
import numpy as np
import pickle


BASE_DIR = Path(__file__).resolve().parent.parent
VECTOR_DIR = BASE_DIR / "vector_store"

MODEL_NAME = "intfloat/multilingual-e5-small"


def create_embeddings():
    documents = load_documents()

    texts = [
        f"passage: {doc.page_content}"
        for doc in documents
    ]

    model = SentenceTransformer(MODEL_NAME)

    embeddings = model.encode(
        texts,
        batch_size=32,
        show_progress_bar=True,
        normalize_embeddings=True
    )

    # 저장 폴더 생성
    VECTOR_DIR.mkdir(parents=True, exist_ok=True)

    # 임베딩 벡터 저장
    np.save(VECTOR_DIR / "embeddings.npy", embeddings)

    # Document 정보 저장
    with open(VECTOR_DIR / "documents.pkl", "wb") as f:
        pickle.dump(documents, f)

    print("\n임베딩 생성 및 저장 완료")
    print("전체 문서 수:", len(documents))
    print("임베딩 행렬 크기:", embeddings.shape)
    print("벡터 차원:", embeddings.shape[1])
    print("저장 위치:", VECTOR_DIR)

    return documents, embeddings


if __name__ == "__main__":
    documents, embeddings = create_embeddings()
