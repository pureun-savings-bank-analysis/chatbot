
import os
from pathlib import Path
from functools import lru_cache

import streamlit as st
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer
from supabase import create_client


# 프로젝트 루트 경로
BASE_DIR = Path(__file__).resolve().parent.parent

# 환경변수 불러오기
load_dotenv(BASE_DIR / ".env")

# 1. 로컬 .env 환경변수 먼저 읽기
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY")

# 2. Streamlit Cloud Secrets 읽기
try:
    SUPABASE_URL = (
        SUPABASE_URL
        or st.secrets.get("SUPABASE_URL")
        or st.secrets.get("supabase", {}).get("url")
    )

    SUPABASE_KEY = (
        SUPABASE_KEY
        or st.secrets.get("SUPABASE_ANON_KEY")
        or st.secrets.get("supabase", {}).get("key")
    )

except Exception as e:
    raise RuntimeError(
        f"Streamlit Secrets 접근 실패: {type(e).__name__}"
    ) from e

MODEL_NAME = "intfloat/multilingual-e5-small"


# 환경변수 확인
if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError(
        "SUPABASE_URL 또는 SUPABASE_ANON_KEY가 설정되지 않았습니다."
    )


# Supabase 연결
supabase = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)


# 임베딩 모델은 최초 한 번만 로드
@lru_cache(maxsize=1)
def get_model():
    return SentenceTransformer(MODEL_NAME)


# Vector 검색
def search_supabase(query, top_k=5):

    model = get_model()

    query_embedding = model.encode(
        f"query: {query}",
        normalize_embeddings=True
    )

    response = supabase.rpc(
        "match_financial_terms",
        {
            "query_embedding": query_embedding.tolist(),
            "match_count": top_k
        }
    ).execute()

    return response.data


# Supabase BM25 토큰 조회
def load_bm25_tokens():

    rows = []

    page_size = 500
    start = 0

    while True:

        response = (
            supabase
            .table("financial_terms_bm25_tokens")
            .select(
                "doc_id, search_tokens, title_tokens, "
                "fingerprint, tokenizer_version"
            )
            .order("doc_id")
            .range(
                start,
                start + page_size - 1
            )
            .execute()
        )

        batch = response.data

        if not batch:
            break

        rows.extend(batch)

        start += len(batch)

    print(
        f"[Supabase BM25 토큰 로딩] "
        f"{len(rows)}개"
    )

    return rows


# 독립 실행 테스트
if __name__ == "__main__":

    query = "BIS 자기자본비율이란 무엇인가?"

    results = search_supabase(query, top_k=5)

    print("\n========== Supabase 검색 결과 ==========")

    for rank, result in enumerate(results, start=1):

        print(f"\n[{rank}위]")
        print("용어:", result["content"].split("\n")[0])
        print("유사도:", round(result["similarity"], 4))
        print("문서 ID:", result["doc_id"])
        print("정의:", result["content"][-300:])
