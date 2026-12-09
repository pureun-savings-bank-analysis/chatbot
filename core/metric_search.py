
from __future__ import annotations

import re
import streamlit as st

from core.data import get_client


def normalize_text(text: str) -> str:
    """검색어의 공백과 특수문자를 정규화한다."""
    return re.sub(r"[^가-힣a-zA-Z0-9]", "", text).lower()


@st.cache_data(ttl=3600)
def load_indicator_catalog() -> list[dict]:
    """Supabase에서 전체 지표 카탈로그를 페이지 단위로 조회한다."""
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
    """질문과 지표명 및 등록된 검색어를 비교한다."""
    query = normalize_text(question)

    if not query:
        return {"status": "not_found", "candidates": []}

    catalog = load_indicator_catalog()
    scored = []

    for item in catalog:
        category = item.get("category") or ""
        keywords = item.get("search_keywords") or []

        aliases = {
    "가계자금 대출": ["가계대출", "가계자금대출"],
}

        candidates = [category, *keywords, *aliases.get(category, [])]
        best_score = 0

        for candidate in candidates:
            keyword = normalize_text(candidate)

            if not keyword:
                continue

            if query == keyword:
                score = 100
            elif keyword in query:
                score = 90
            elif query in keyword and len(query) >= 3:
                score = 70
            else:
                score = 0

            best_score = max(best_score, score)

        if best_score > 0:
            scored.append({
                **item,
                "score": best_score
            })

    if not scored:
        return {"status": "not_found", "candidates": []}

    scored.sort(key=lambda x: x["score"], reverse=True)

    top_score = scored[0]["score"]
    top_candidates = [
        item for item in scored
        if item["score"] == top_score
    ]

    if len(top_candidates) > 1:
        return {
            "status": "ambiguous",
            "candidates": top_candidates[:5]
        }

    return {
        "status": "matched",
        "indicator": top_candidates[0],
        "candidates": top_candidates
    }

@st.cache_data(ttl=3600)
def load_metric_names() -> list[str]:
    """metrics 테이블에 등록된 지표명 조회"""
    client = get_client()

    response = (
        client.table("metrics")
        .select("metric")
        .range(0, 999)
        .execute()
    )

    return sorted({
        row["metric"]
        for row in (response.data or [])
        if row.get("metric")
    })


def search_metrics(question: str) -> dict:
    """질문에서 metrics 테이블의 지표명을 검색"""

    query = normalize_text(question)

    if not query:
        return {"status": "not_found"}

    aliases = {
        "ROA": ["총자산순이익률"],
        "ROE": ["자기자본이익률"],
        "NIM": ["순이자마진", "순이자마진율"],
        "BIS비율": ["BIS자기자본비율", "자기자본비율"],
        "고정이하여신비율": ["NPL", "NPL비율", "부실채권비율"],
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

    matched.sort(key=lambda x: x["score"], reverse=True)

    best_score = matched[0]["score"]
    best = [
        item for item in matched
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
