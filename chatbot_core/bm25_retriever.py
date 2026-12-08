
import re
import time
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from kiwipiepy import Kiwi
from rank_bm25 import BM25Okapi


# ==================================================
# 1. 기본 설정
# ==================================================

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

TOKENIZER_VERSION = 1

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


# ==================================================
# 2. 금융용어 사용자 사전
# ==================================================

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


# ==================================================
# 3. BM25 검색 클래스
# ==================================================

class BM25Retriever:

    # --------------------------------------------------
    # 3-1. 초기화
    # --------------------------------------------------

    def __init__(
        self,
        data_path=DATA_PATH,
        alpha=ALPHA,
        use_supabase=True
    ):

        total_start = time.perf_counter()

        self.alpha = alpha
        self.use_supabase = use_supabase

        # Kiwi 초기화
        start = time.perf_counter()

        self.kiwi = Kiwi()

        for term in FINANCE_TERMS:
            self.kiwi.add_user_word(term, "NNG")

        print(
            f"[Kiwi 초기화] "
            f"{time.perf_counter() - start:.2f}초"
        )

        # 데이터 로딩
        start = time.perf_counter()

        self.df = self.load_data(
            data_path,
            use_supabase
        )

        print(
            f"[데이터 로딩] "
            f"{time.perf_counter() - start:.2f}초"
        )

        print(f"[문서 개수] {len(self.df)}개")

        # BM25 인덱스 생성
        start = time.perf_counter()

        self.build_index()

        print(
            f"[BM25 전체 인덱스 생성] "
            f"{time.perf_counter() - start:.2f}초"
        )

        print(
            f"[전체 BM25 초기화] "
            f"{time.perf_counter() - total_start:.2f}초"
        )

    # --------------------------------------------------
    # 3-2. 금융용어 띄어쓰기 정규화
    # --------------------------------------------------

    def normalize_finance(self, text):

        text = str(text)

        for term in sorted(
            FINANCE_TERMS,
            key=len,
            reverse=True
        ):

            pattern = r"\s*".join(
                map(re.escape, term)
            )

            text = re.sub(
                pattern,
                term,
                text
            )

        return text

    # --------------------------------------------------
    # 3-3. 최종 토큰화 함수
    # --------------------------------------------------

    def tokenize(self, text):

        text = self.normalize_finance(text)

        # 동의어 정규화
        for variant, standard in SYNONYM_MAP.items():

            text = text.replace(
                variant,
                standard
            )

        text = self.normalize_finance(text)

        # 형태소 분석 및 품사 필터링
        return [
            token.form.lower()
            for token in self.kiwi.tokenize(text)
            if token.tag.split("-")[0] in KEEP_TAGS
        ]

    # --------------------------------------------------
    # 3-4. 데이터 불러오기 및 전처리
    # --------------------------------------------------

    def load_data(
        self,
        data_path,
        use_supabase=True
    ):

        if use_supabase:

            from chatbot_core.supabase_search import supabase

            rows = []

            page_size = 500
            start = 0

            while True:

                response = (
                    supabase.table("financial_terms_bm25")
                    .select("*")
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

            df = pd.DataFrame(rows)

        else:

            df = pd.read_csv(
                data_path,
                encoding="utf-8-sig"
            )

        # 필수 컬럼 확인
        required_cols = set(
            SEARCH_COLS + RESULT_COLS
        )

        missing_cols = (
            required_cols - set(df.columns)
        )

        if missing_cols:

            raise ValueError(
                f"필수 컬럼 누락: {missing_cols}"
            )

        # doc_id 검증
        if df["doc_id"].isna().any():

            raise ValueError(
                "doc_id 결측값 존재"
            )

        if df["doc_id"].duplicated().any():

            raise ValueError(
                "중복 doc_id 존재"
            )

        # 문서 정렬
        df = (
            df.sort_values("doc_id")
            .reset_index(drop=True)
        )

        # 검색 컬럼 결측값 처리
        df[SEARCH_COLS] = (
            df[SEARCH_COLS]
            .fillna("")
            .astype(str)
        )

        # 검색용 별칭 보완
        for doc_id, aliases in ALIAS_UPDATES.items():

            mask = df["doc_id"].eq(doc_id)

            df.loc[mask, "aliases"] = (
                df.loc[mask, "aliases"]
                + " "
                + aliases
            ).str.strip()

        # 전체 검색 텍스트 구성
        df["search_text"] = (
            df[SEARCH_COLS]
            .agg(" ".join, axis=1)
            .str.replace(
                r"\s+",
                " ",
                regex=True
            )
            .str.strip()
        )

        # 용어명 및 별칭 검색 텍스트 구성
        df["title_text"] = (
            df["term"].fillna("").astype(str)
            + " "
            + df["aliases"]
        )

        return df.reset_index(drop=True)

    # --------------------------------------------------
    # 3-5. Fingerprint 계산
    # --------------------------------------------------

    def calculate_fingerprint(self):

        config = {
            "version": TOKENIZER_VERSION,
            "finance_terms": FINANCE_TERMS,
            "keep_tags": sorted(KEEP_TAGS),
            "synonym_map": SYNONYM_MAP,
            "alias_updates": ALIAS_UPDATES
        }

        config_text = json.dumps(
            config,
            ensure_ascii=False,
            sort_keys=True
        )

        data_hash = pd.util.hash_pandas_object(
            self.df[
                ["doc_id", "search_text", "title_text"]
            ],
            index=False
        ).values.tobytes()

        fingerprint = hashlib.sha256(
            config_text.encode("utf-8") + data_hash
        ).hexdigest()

        return fingerprint

    # --------------------------------------------------
    # 3-6. Supabase 토큰 캐시 불러오기 및 검증
    # --------------------------------------------------

    def load_cached_tokens(self):

        from chatbot_core.supabase_search import load_bm25_tokens

        expected_fingerprint = (
            self.calculate_fingerprint()
        )

        rows = load_bm25_tokens()

        if not rows:
            raise ValueError(
                "Supabase 토큰 데이터가 비어 있습니다."
            )

        if len(rows) != len(self.df):
            raise ValueError(
                f"문서 수 불일치: "
                f"원본 {len(self.df)}개 / "
                f"캐시 {len(rows)}개"
            )

        cache_df = pd.DataFrame(rows)

        required_cols = {
            "doc_id",
            "search_tokens",
            "title_tokens",
            "fingerprint",
            "tokenizer_version"
        }

        missing_cols = (
            required_cols - set(cache_df.columns)
        )

        if missing_cols:
            raise ValueError(
                f"캐시 필수 컬럼 누락: {missing_cols}"
            )

        # 캐시 doc_id 검증
        if cache_df["doc_id"].isna().any():
            raise ValueError(
                "캐시 doc_id에 결측값이 있습니다."
            )

        if cache_df["doc_id"].duplicated().any():
            raise ValueError(
                "캐시에 중복 doc_id가 있습니다."
            )

        # 원본과 캐시의 문서 ID 일치 여부
        source_ids = self.df["doc_id"].astype(str).tolist()

        cache_ids = (
            cache_df["doc_id"]
            .astype(str)
            .tolist()
        )

        if set(source_ids) != set(cache_ids):
            raise ValueError(
                "원본 데이터와 캐시의 doc_id가 일치하지 않습니다."
            )

        # Fingerprint 검증
        fingerprints = (
            cache_df["fingerprint"]
            .dropna()
            .unique()
            .tolist()
        )

        if len(fingerprints) != 1:
            raise ValueError(
                "캐시 Fingerprint가 일관되지 않습니다."
            )

        if fingerprints[0] != expected_fingerprint:
            raise ValueError(
                "Fingerprint가 일치하지 않습니다. "
                "데이터 또는 토크나이저 설정이 변경되었습니다."
            )

        # 토크나이저 버전 검증
        versions = set(
            cache_df["tokenizer_version"].tolist()
        )

        if versions != {TOKENIZER_VERSION}:
            raise ValueError(
                f"토크나이저 버전 불일치: {versions}"
            )

        # 토큰 데이터 검증
        for row in rows:

            if not isinstance(
                row["search_tokens"], list
            ):
                raise ValueError(
                    f"{row['doc_id']}: 본문 토큰 형식 오류"
                )

            if not isinstance(
                row["title_tokens"], list
            ):
                raise ValueError(
                    f"{row['doc_id']}: 제목 토큰 형식 오류"
                )

            if not all(
                isinstance(token, str)
                for token in row["search_tokens"]
            ):
                raise ValueError(
                    f"{row['doc_id']}: 본문 토큰 데이터 오류"
                )

            if not all(
                isinstance(token, str)
                for token in row["title_tokens"]
            ):
                raise ValueError(
                    f"{row['doc_id']}: 제목 토큰 데이터 오류"
                )

        # doc_id를 기준으로 원본 데이터 순서에 맞게 재배열
        token_map = {
            str(row["doc_id"]): row
            for row in rows
        }

        search_corpus = []
        title_corpus = []

        for doc_id in source_ids:

            row = token_map[str(doc_id)]

            search_corpus.append(
                row["search_tokens"]
            )

            title_corpus.append(
                row["title_tokens"]
            )

        print(
            "[BM25 캐시 검증 완료] "
            f"Fingerprint: {expected_fingerprint}"
        )

        print(
            "[BM25 캐시 사용] "
            f"{len(search_corpus)}개 문서"
        )

        return search_corpus, title_corpus

    # --------------------------------------------------
    # 3-7. BM25 검색 객체 생성 및 시간 측정
    # --------------------------------------------------

    def build_index(self):

        search_corpus = None
        title_corpus = None

        # 1. Supabase 캐시 사용 시도
        if self.use_supabase:

            try:

                start = time.perf_counter()

                (
                    search_corpus,
                    title_corpus
                ) = self.load_cached_tokens()

                print(
                    f"[Supabase 토큰 캐시 로딩 및 검증] "
                    f"{time.perf_counter() - start:.2f}초"
                )

                self.df["tokens"] = search_corpus
                self.title_tokens = title_corpus

            except Exception as e:

                print(
                    "[BM25 캐시 사용 실패] "
                    f"{e}"
                )

                print(
                    "[기존 방식으로 전환] "
                    "Kiwi 토큰화를 실행합니다."
                )

                search_corpus = None
                title_corpus = None

        # 2. 캐시를 사용할 수 없으면 기존 Kiwi 토큰화
        if search_corpus is None:

            start = time.perf_counter()

            search_corpus = (
                self.df["search_text"]
                .apply(self.tokenize)
                .tolist()
            )

            print(
                f"[검색 텍스트 토큰화] "
                f"{time.perf_counter() - start:.2f}초"
            )

            start = time.perf_counter()

            title_corpus = (
                self.df["title_text"]
                .apply(self.tokenize)
                .tolist()
            )

            print(
                f"[제목 텍스트 토큰화] "
                f"{time.perf_counter() - start:.2f}초"
            )

            self.df["tokens"] = search_corpus
            self.title_tokens = title_corpus

        # 3. 전체 검색용 BM25 인덱스
        start = time.perf_counter()

        self.bm25 = BM25Okapi(
            search_corpus,
            k1=K1,
            b=B,
            epsilon=EPSILON
        )

        print(
            f"[전체 BM25 인덱스 생성] "
            f"{time.perf_counter() - start:.2f}초"
        )

        # 4. 제목 검색용 BM25 인덱스
        start = time.perf_counter()

        self.bm25_title = BM25Okapi(
            title_corpus,
            k1=K1,
            b=B,
            epsilon=EPSILON
        )

        print(
            f"[제목 BM25 인덱스 생성] "
            f"{time.perf_counter() - start:.2f}초"
        )

    # --------------------------------------------------
    # 3-8. 최종 키워드 검색 함수
    # --------------------------------------------------

    def search(
        self,
        query,
        top_k=TOP_K
    ):

        query_tokens = self.tokenize(query)

        base_scores = self.bm25.get_scores(
            query_tokens
        )

        title_scores = self.bm25_title.get_scores(
            query_tokens
        )

        # 제목 검색 가중치 적용
        scores = (
            base_scores
            + self.alpha * title_scores
        )

        # 점수 내림차순 정렬
        top_indices = np.argsort(
            -scores,
            kind="stable"
        )

        top_indices = [
            i
            for i in top_indices
            if scores[i] > 0
        ][:max(0, top_k)]

        results = (
            self.df.iloc[top_indices][RESULT_COLS]
            .copy()
        )

        results["score"] = scores[top_indices]

        results["rank"] = range(
            1,
            len(results) + 1
        )

        return results.reset_index(drop=True)


# ==================================================
# 4. 독립 실행 테스트
# ==================================================

if __name__ == "__main__":

    retriever = BM25Retriever()

    print(
        "\nBM25 등록 문서 수:",
        len(retriever.df)
    )

    results = retriever.search(
        "BIS 자기자본비율이 뭐야?"
    )

    print("\n========== BM25 검색 결과 ==========")

    print(
        results[
            ["rank", "doc_id", "term", "score"]
        ].to_string(index=False)
    )
