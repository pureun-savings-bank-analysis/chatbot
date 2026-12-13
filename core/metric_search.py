
from __future__ import annotations

import re
import streamlit as st

from core.data import get_client


def normalize_text(text: str) -> str:
    """검색어의 공백과 특수문자를 정규화한다."""
    return re.sub(r"[^가-힣a-zA-Z0-9]", "", str(text)).lower()


@st.cache_data(ttl=300)
def load_indicator_catalog() -> list[dict]:
    """Supabase에서 전체 FISIS 지표 카탈로그를 페이지 단위로 조회한다."""
    client = get_client()

    columns = (
        "table_name, category, code, value_type, "
        "unit, search_keywords"
    )

    all_data = []
    page_size = 1000
    offset = 0

    while True:
        response = (
            client.table("fisis_indicator_catalog")
            .select(columns)
            .range(offset, offset + page_size - 1)
            .execute()
        )

        batch = response.data or []
        all_data.extend(batch)

        if len(batch) < page_size:
            break

        offset += page_size

    return all_data


def search_indicators(question: str) -> dict:
    """질문 의도와 표·항목·단위·검색어를 종합해 FISIS 지표를 검색한다."""

    query = normalize_text(question)

    if not query:
        return {"status": "not_found", "candidates": []}

    catalog = load_indicator_catalog()
    scored = []

    aliases = {
        "가계자금 대출": ["가계대출", "가계자금대출"],
    }

    # 비율 조회 의도
    wants_ratio = bool(
        re.search(r"구성비|비중|비율|퍼센트|%", question)
    )

    # 금액 조회 의도
    wants_total_amount = bool(
        re.search(
            r"총\s*(?:자산|대출금|유형자산)"
            r"|(?:최신|현재|당분기|조회)?\s*"
            r"(?:유형자산|총자산|총대출금)",
            question,
        )
    )

    # 유동성 항목을 명시했는지 확인
    wants_liquidity = "유동성" in query

    # 일반 자기자본 검색 의도
    equity_keywords = [
        "자기자본",
        "자본총계",
        "순자산",
        "총자본",
    ]

    wants_general_equity = (
        any(keyword in query for keyword in equity_keywords)
        and "bis" not in query
    )

    # BIS 관련 질문인지 확인
    wants_bis = "bis" in query

    for item in catalog:
        category = item.get("category") or ""
        table_name = item.get("table_name") or ""
        value_type_raw = item.get("value_type") or ""
        unit_raw = item.get("unit") or ""

        keywords = item.get("search_keywords") or []

        candidates = [
            (category, "category"),
            *[(keyword, "keyword") for keyword in keywords],
            *[
                (alias, "alias")
                for alias in aliases.get(category, [])
            ],
        ]

        best_score = 0
        best_keyword = ""

        for candidate, candidate_type in candidates:
            keyword = normalize_text(candidate)

            if not keyword:
                continue

            if query == keyword:
                score = 1000 + len(keyword) * 3

            elif keyword in query:
                if candidate_type == "category":
                    score = 100 + len(keyword)
                else:
                    score = 300 + len(keyword) * 3

            elif query in keyword and len(query) >= 3:
                score = 70 + len(query)

            else:
                score = 0

            if score > best_score:
                best_score = score
                best_keyword = candidate

        if best_score == 0:
            continue

        value_type = normalize_text(value_type_raw)
        unit = normalize_text(unit_raw)
        normalized_table = normalize_text(table_name)
        normalized_category = normalize_text(category)

        # 질문에 당분기·누계 등 지표 유형이 명시된 경우
        if value_type and value_type in query:
            best_score += 500

        # 구성비·비중·비율 요청
        if wants_ratio:
            if (
                "구성비" in value_type
                or "%" in unit_raw
            ):
                best_score += 400
            else:
                best_score -= 300

        # 금액 요청
        elif wants_total_amount:
            if (
                "%" in unit_raw
                or "구성비" in value_type
            ):
                best_score -= 500

            elif (
                "금액" in value_type
                or "백만원" in unit_raw
            ):
                best_score += 500

        # 일반 자기자본 검색 시 자본총계 우선
        if wants_general_equity:

            # 자본총계 항목만 우선 대상으로 설정
            if normalized_category == "자본총계":
                best_score += 1000

                # 일반 재무상태표의 자본총계 우선
                if "요약재무상태표부채및자본" in normalized_table:
                    best_score += 700

                # 기본은 금액 조회
                if not wants_ratio:
                    if (
                        "금액" in value_type
                        and "백만원" in unit
                    ):
                        best_score += 500
                    else:
                        best_score -= 300

            # 부채 및 자본총계는 자기자본과 다른 지표
            elif normalized_category == "부채및자본총계":
                best_score -= 1000

            # 유동성·자산건전성 등 별도 영역의 자기자본은 후순위
            elif (
                "유동성" in normalized_table
                or "자산건전성" in normalized_table
                or "bis" in normalized_table
            ):
                best_score -= 500

        # BIS를 명시한 경우 BIS 관련 지표 우선
        if wants_bis:
            if (
                "bis" in normalized_table
                or "bis" in normalized_category
                or "bis" in normalize_text(" ".join(keywords))
            ):
                best_score += 700

        # 유형자산 검색 시 재무상태표 자산 항목 우선
        if "유형자산" in query:
            if "재무상태표자산" in normalized_table:
                best_score += 700

            if normalized_category == "유형자산":
                best_score += 300

            if "유동성" in normalized_table:
                if wants_liquidity:
                    best_score += 700
                else:
                    best_score -= 300

        # 유동성 유형자산을 명시적으로 요청한 경우
        if wants_liquidity and "유동성" in normalized_table:
            best_score += 500

        if best_score > 0:
            scored.append({
                **item,
                "score": best_score,
                "matched_keyword": best_keyword,
            })

    if not scored:
        return {
            "status": "not_found",
            "candidates": [],
        }

    scored.sort(
        key=lambda x: x["score"],
        reverse=True,
    )

    top_score = scored[0]["score"]

    top_candidates = [
        item
        for item in scored
        if item["score"] == top_score
    ]

    if len(top_candidates) > 1:
        return {
            "status": "ambiguous",
            "candidates": top_candidates[:5],
        }

    return {
        "status": "matched",
        "indicator": top_candidates[0],
        "candidates": top_candidates,
    }


@st.cache_data(ttl=300)
def load_metric_names() -> list[str]:
    """metrics 테이블의 지표명을 페이지 단위로 조회한다."""

    client = get_client()

    all_data = []
    page_size = 1000
    offset = 0

    while True:
        response = (
            client.table("metrics")
            .select("metric")
            .range(offset, offset + page_size - 1)
            .execute()
        )

        batch = response.data or []
        all_data.extend(batch)

        if len(batch) < page_size:
            break

        offset += page_size

    return sorted({
        row["metric"]
        for row in all_data
        if row.get("metric")
    })


def search_metrics(question: str) -> dict:
    """질문에서 metrics 테이블의 지표명을 검색한다."""

    query = normalize_text(question)

    if not query:
        return {"status": "not_found"}

    aliases = {
        "ROA": ["총자산순이익률"],
        "ROE": ["자기자본이익률"],
        "NIM": ["순이자마진", "순이자마진율"],
        "BIS비율": ["BIS자기자본비율", "자기자본비율"],
        "고정이하여신비율": [
            "NPL",
            "NPL비율",
            "부실채권비율",
        ],
    }

    metric_names = load_metric_names()
    matched = []

    for metric in metric_names:
        keywords = [metric, *aliases.get(metric, [])]

        for keyword in keywords:
            normalized = normalize_text(keyword)

            if normalized and normalized in query:
                matched.append({
                    "metric": metric,
                    "matched_keyword": keyword,
                    "score": len(normalized),
                })

    if not matched:
        return {"status": "not_found"}

    matched.sort(
        key=lambda x: x["score"],
        reverse=True,
    )

    best_score = matched[0]["score"]

    best = [
        item
        for item in matched
        if item["score"] == best_score
    ]

    unique_metrics = list({
        item["metric"] for item in best
    })

    if len(unique_metrics) > 1:
        return {
            "status": "ambiguous",
            "candidates": unique_metrics,
        }

    return {
        "status": "matched",
        "metric": unique_metrics[0],
    }
