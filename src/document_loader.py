
import pandas as pd
from pathlib import Path
from langchain_core.documents import Document

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "df_final_search.csv"

def load_documents():
    df = pd.read_csv(DATA_PATH)
    df = df.drop(columns=["Unnamed: 0"], errors="ignore")
    df = df.where(pd.notna(df), None)

    documents = []

    for _, row in df.iterrows():
        parts = [f"용어: {row['term']}"]

        if row["aliases"] is not None and str(row["aliases"]).strip():
            parts.append(f"별칭: {row['aliases']}")

        if row["search_keywords"] is not None and str(row["search_keywords"]).strip():
            parts.append(f"검색어: {row['search_keywords']}")

        if row["related_terms"] is not None and str(row["related_terms"]).strip():
            parts.append(f"관련 용어: {row['related_terms']}")

        parts.append(f"정의: {row['definition']}")

        page_content = "\n".join(parts)

        metadata = {
            "doc_id": str(row["doc_id"]),
            "term_id": str(row["term_id"]),
            "source": str(row["source"]),
            "indicator_category": str(row["indicator_category"]),
            "related_terms": str(row["related_terms"]) if row["related_terms"] is not None else "",
            "status": str(row["status"]),
        }

        documents.append(
            Document(
                page_content=page_content,
                metadata=metadata
            )
        )

    return documents
