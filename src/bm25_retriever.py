
import re
from pathlib import Path

import numpy as np
import pandas as pd
from kiwipiepy import Kiwi
from rank_bm25 import BM25Okapi


# 1. 기본 설정

DATA_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "financial_final.csv"
)

K1 = 1.5
B = 0.75
EPSILON = 0.25
ALPHA = 0.25
TOP_K = 5

SEARCH_COLS = [
    "term",
    "aliases",
    "definition_norm",
    "related_terms"
]

RESULT_COLS = [
    "doc_id",
    "term",
    "definition",
    "source",
    "indicator_category"
]


# 2. 금융용어 사용자 사전

FINANCE_TERMS = [
    "자기자본비율",
    "위험가중자산",
    "고정이하여신비율",
    "손실위험도가중여신비율",
    "연체율",
    "당기순이익",
    "총자산이익률",
    "총자산이익율",
    "자기자본이익률",
    "자기자본순이익율",
    "구조적이익률",
    "순이자마진",
    "유동성비율",
    "예대율",
    "자금조달갭"
]

KEEP_TAGS = {
    "NNG", "NNP", "VV", "VA",
    "MAG", "SL", "SN", "NR", "XR"
}

SYNONYM_MAP = {
    "총자산이익율": "총자산이익률",
    "총자산순이익률": "총자산이익률",
    "총자산순이익율": "총자산이익률"
}

ALIAS_UPDATES = {
    "KDI_2475": "ROA 총자산이익률 총자산순이익률"
}


# 3. BM25 검색 클래스

class BM25Retriever:

    def __init__(self, data_path=DATA_PATH, alpha=ALPHA,
             use_supabase=True):
        self.alpha = alpha

        # Kiwi 초기화 및 사용자 사전 등록
        self.kiwi = Kiwi()

        for term in FINANCE_TERMS:
            self.kiwi.add_user_word(term, "NNG")

        # 데이터 불러오기 및 BM25 객체 생성
        self.df = self.load_data(data_path, use_supabase)
        self.build_index()

    # 3-1. 금융용어 띄어쓰기 정규화
    def normalize_finance(self, text):
        text = str(text)

        for term in sorted(
            FINANCE_TERMS, key=len, reverse=True
        ):
            pattern = r"\s*".join(map(re.escape, term))
            text = re.sub(pattern, term, text)

        return text

    # 3-2. 최종 토큰화 함수
    def tokenize(self, text):
        text = self.normalize_finance(text)

        # 동의어 정규화
        for variant, standard in SYNONYM_MAP.items():
            text = text.replace(variant, standard)

        text = self.normalize_finance(text)

        # 형태소 분석, 품사 필터링, 소문자 변환
        return [
            t.form.lower()
            for t in self.kiwi.tokenize(text)
            if t.tag.split("-")[0] in KEEP_TAGS
        ]

        # 3-3. 데이터 불러오기 및 전처리
    def load_data(self, data_path, use_supabase=True):

        if use_supabase:
            from src.supabase_search import supabase

            rows = []
            page_size = 500
            start = 0

            while True:
                response = (
                    supabase.table("financial_terms_bm25")
                    .select("*")
                    .order("doc_id")
                    .range(start, start + page_size - 1)
                    .execute()
                )

                batch = response.data

                if not batch:
                    break

                rows.extend(batch)
                start += len(batch)

            df = pd.DataFrame(rows)

        else:
            df = pd.read_csv(
                data_path, encoding="utf-8-sig"
            )

        required_cols = set(SEARCH_COLS + RESULT_COLS)
        missing_cols = required_cols - set(df.columns)

        if missing_cols:
            raise ValueError(
                f"필수 컬럼 누락: {missing_cols}"
            )

        if df["doc_id"].isna().any():
            raise ValueError("doc_id 결측값 존재")

        if df["doc_id"].duplicated().any():
            raise ValueError("중복 doc_id 존재")

        df = df.sort_values("doc_id").reset_index(drop=True)

        df[SEARCH_COLS] = (
            df[SEARCH_COLS].fillna("").astype(str)
        )

        # 검색용 별칭 보완
        for doc_id, aliases in ALIAS_UPDATES.items():
            mask = df["doc_id"].eq(doc_id)

            df.loc[mask, "aliases"] = (
                df.loc[mask, "aliases"]
                + " " + aliases
            ).str.strip()

        # 전체 검색 텍스트 구성
        df["search_text"] = (
            df[SEARCH_COLS]
            .agg(" ".join, axis=1)
            .str.replace(r"\s+", " ", regex=True)
            .str.strip()
        )

        # 용어명 및 별칭 검색 텍스트 구성
        df["title_text"] = (
            df["term"] + " " + df["aliases"]
        )

        return df.reset_index(drop=True)

    # 3-4. BM25 검색 객체 생성
    def build_index(self):
        self.df["tokens"] = (
            self.df["search_text"].apply(self.tokenize)
        )

        title_corpus = (
            self.df["title_text"]
            .apply(self.tokenize)
            .tolist()
        )

        self.bm25 = BM25Okapi(
            self.df["tokens"].tolist(),
            k1=K1,
            b=B,
            epsilon=EPSILON
        )

        self.bm25_title = BM25Okapi(
            title_corpus,
            k1=K1,
            b=B,
            epsilon=EPSILON
        )

    # 3-5. 최종 키워드 검색 함수
    def search(self, query, top_k=TOP_K):
        query_tokens = self.tokenize(query)

        base_scores = self.bm25.get_scores(query_tokens)
        title_scores = self.bm25_title.get_scores(
            query_tokens
        )

        scores = base_scores + self.alpha * title_scores

        top_indices = np.argsort(-scores, kind="stable")
        top_indices = [
            i for i in top_indices if scores[i] > 0
        ][:max(0, top_k)]

        results = (
            self.df.iloc[top_indices][RESULT_COLS].copy()
        )

        results["score"] = scores[top_indices]
        results["rank"] = range(1, len(results) + 1)

        return results.reset_index(drop=True)


# 4. 독립 실행 테스트

if __name__ == "__main__":

    retriever = BM25Retriever()

    print("BM25 등록 문서 수:", len(retriever.df))

    results = retriever.search(
        "BIS 자기자본비율이 뭐야?"
    )

    print(
        results[
            ["rank", "doc_id", "term", "score"]
        ].to_string(index=False)
    )
