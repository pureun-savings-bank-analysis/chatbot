
import pandas as pd
from pathlib import Path
from langchain_core.documents import Document


# 1. 프로젝트 경로 설정
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "real_df_final(kdi+800+add).csv"


def load_documents():
    # 2. CSV 불러오기
    df = pd.read_csv(DATA_PATH)

    # 불필요한 인덱스 컬럼 제거
    df = df.drop(columns=["Unnamed: 0"], errors="ignore")

    # 3. 결측값 처리
    df = df.where(pd.notna(df), None)

    documents = []

    # 4. 행마다 LangChain Document 생성
    for _, row in df.iterrows():

        # 임베딩에 사용할 본문 구성
        parts = [f"용어: {row['term']}"]

        if row["aliases"] is not None and str(row["aliases"]).strip():
            parts.append(f"별칭: {row['aliases']}")

        parts.append(f"정의: {row['definition']}")

        page_content = "\n".join(parts)

        # 검색 및 출처 확인에 사용할 metadata
        metadata = {
            "doc_id": str(row["doc_id"]),
            "term_id": str(row["term_id"]),
            "source": str(row["source"]),
            "indicator_category": str(row["indicator_category"]),
            "related_terms": (
                str(row["related_terms"])
                if row["related_terms"] is not None
                else ""
            ),
            "status": str(row["status"]),
        }

        documents.append(
            Document(
                page_content=page_content,
                metadata=metadata
            )
        )

    return documents


# 5. 실행 및 검증
if __name__ == "__main__":
    documents = load_documents()

    print(f"전체 Document 수: {len(documents)}")
    print(
        "고유 doc_id 수:",
        len(set(doc.metadata["doc_id"] for doc in documents))
    )

    print("\n[첫 번째 Document]")
    print(documents[0])
