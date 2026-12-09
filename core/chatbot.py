
from __future__ import annotations

import re
from dataclasses import dataclass, field


CONNECTED = True


@dataclass
class Answer:
    text: str
    pages: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)
    chart_id: str | None = None

# 수치 조회 의도가 있는 질문인지 판별

# 수치 조회 의도가 있는 질문인지 판별
def is_metric_question(question: str) -> bool:
    metric_patterns = [
        r"얼마",
        r"몇\s*(?:%|퍼센트|이야|인가|인가요)?",
        r"수치",
        r"값을?\s*(?:알려|보여|조회)",
        r"조회해",
        r"보여줘",
        r"추이",
        r"시계열",
        r"변동\s*추이",
        r"흐름",
        r"전년",
        r"작년",
        r"지난해",
        r"\d+\s*년\s*전",
        r"\d{4}\s*년",
        r"평균",
        r"비교",
        r"증가",
        r"감소",
        r"상승",
        r"하락",
        r"높아",
        r"낮아",
        r"비해",
        r"대비",
        r"타\s*은행",
        r"타\s*저축은행",
        r"업계",
        r"저축은행\s*평균",
    ]

    return any(
        re.search(pattern, question)
        for pattern in metric_patterns
    )



def format_value(value, unit: str) -> str:
    if value is None:
        return "값 없음"

    return f"{value:,.4f}".rstrip("0").rstrip(".") + (unit or "")


def metric_answer(question: str) -> str | None:
    from core.metric_search import (
        search_metrics,
        search_indicators,
    )

    from core.metric_query import (
        get_indicator_value,
        get_previous_year_value,
        get_metric_comparison,
        get_metric_table_value,
        get_metric_table_history,
    )

    # 질문 의도 판별
    is_analysis = bool(
        re.search(r"왜|원인|이유|어째서", question)
    )
        # 특정 연도 및 월 추출
    year_match = re.search(r"(20\d{2})\s*년", question)
    month_match = re.search(r"(20\d{2})\s*년\s*(\d{1,2})\s*월", question)

    requested_year = (
        int(year_match.group(1))
        if year_match
        else None
    )

    requested_month = (
        int(month_match.group(2))
        if month_match
        else None
    )

    is_previous_year = bool(
        re.search(
            r"\d+\s*년\s*전|전년\s*동기|작년|지난해",
            question,
        )
    )

    is_comparison = bool(
        re.search(
            r"평균|비교|비해|대비|타\s*은행|타\s*저축은행|업계|전년|변화|작년|추이|"
            r"왜|원인|이유|어째서|낮아|하락|감소|상승|증가|악화|개선",
            question,
        )
    )

    # ==================================================
    # 1. metrics 테이블 우선 검색
    # ==================================================

    metric_search = search_metrics(question)

    if metric_search["status"] == "ambiguous":
        candidates = metric_search.get("candidates", [])

        return (
            "여러 지표가 검색되어 정확한 지표를 특정하기 어렵습니다.\n\n"
            "**조회 가능한 지표 후보**\n"
            + "\n".join(f"- {name}" for name in candidates)
            + "\n\n원하는 지표의 정확한 명칭을 알려주세요."
        )

    if metric_search["status"] == "matched":
        metric = metric_search["metric"]

        # metrics 테이블 조회 함수
        def get_table_value(
            entity: str,
            period: str | None = None,
        ) -> dict:
            return get_metric_table_value(
                metric=metric,
                period=period,
                entity=entity,
            )

        # 푸른저축은행 최신 데이터

        # --------------------------------------------------
        # 1-0. 특정 연도 및 월 조회 (metrics 우선, FISIS 보완)
        # --------------------------------------------------
        if requested_year is not None:
            # 월을 지정하지 않으면 분기별 데이터 조회
            months = (
                [requested_month]
                if requested_month is not None
                else [3, 6, 9, 12]
            )

            periods = [
                f"{requested_year}.{month:02d}"
                for month in months
            ]

            # metrics에서 먼저 조회
            year_results = []

            # FISIS는 metrics에 데이터가 없는 기간에만 사용
            fisis_search = None

            for period in periods:
                result = get_table_value(
                    "푸른저축은행",
                    period,
                )

                if result.get("status") == "success":
                    year_results.append({
                        "period": period,
                        "value": result.get("value"),
                        "unit": result.get("unit", ""),
                        "source": result.get("source", "metrics"),
                        "method": result.get("calculation_method", ""),
                        "origin": "metrics",
                    })
                    continue

                # metrics에 해당 기간 데이터가 없으면 FISIS 조회
                if fisis_search is None:
                    fisis_search = search_indicators(question)

                if fisis_search.get("status") == "matched":
                    indicator = fisis_search["indicator"]

                    fisis_result = get_indicator_value(
                        indicator,
                        period=period,
                    )

                    if fisis_result.get("status") == "success":
                        year_results.append({
                            "period": period,
                            "value": fisis_result.get("value"),
                            "unit": fisis_result.get("unit", ""),
                            "source": fisis_result.get("source", "FISIS"),
                            "method": fisis_result.get("calculation_method", ""),
                            "origin": "FISIS",
                        })

            if not year_results:
                return (
                    f"**{metric}**의 {requested_year}년 데이터가 "
                    "metrics와 FISIS 모두에서 확인되지 않았습니다."
                )

            lines = [
                f"**{metric} {requested_year}년 조회 결과**",
                "",
                "| 기준 기간 | 조회값 | 데이터 출처 | 산출 방식 |",
                "|---|---:|---|---|",
            ]

            for row in year_results:
                lines.append(
                    f"| {row['period']} | "
                    f"{format_value(row['value'], row['unit'])} | "
                    f"{row['origin']} | "
                    f"{row.get('method') or '미제공'} |"
                )

            missing_periods = [
                period
                for period in periods
                if period not in [row["period"] for row in year_results]
            ]

            if missing_periods:
                lines.extend([
                    "",
                    f"- 데이터 미확인 기간: {', '.join(missing_periods)}",
                ])

            lines.extend([
                "",
                "- 데이터 출처 및 산출 방식은 조회된 원천 데이터를 기준으로 표시했습니다.",
            ])

            return "\n".join(lines)

        latest = get_table_value("푸른저축은행")

        if latest.get("status") != "success":
            return latest.get(
                "message",
                "metrics 테이블에서 해당 지표를 조회하지 못했습니다.",
            )

        # --------------------------------------------------
        # 1-1. 전년 동기 단순 조회
        # --------------------------------------------------

        if is_previous_year and not is_analysis:
            year, month = map(
                int,
                latest["period"].split("."),
            )

            years_ago_match = re.search(r"(\d+)\s*년\s*전", question)
            years_ago = (
                int(years_ago_match.group(1))
                if years_ago_match
                else 1
            )

            previous_period = f"{year - years_ago}.{month:02d}"

            previous = get_table_value(
                "푸른저축은행",
                previous_period,
            )

            if previous.get("status") != "success":
                return (
                    f"**{metric}**의 최신 데이터는 있지만 "
                    f"{previous_period} 데이터는 없습니다."
                )

            return (
                f"**{metric}의 {years_ago}년 전 동기 조회 결과**\n\n"
                f"- 기준 기간: {previous['period']}\n"
                f"- 조회값: **{format_value(previous['value'], previous['unit'])}**\n"
                f"- 데이터 출처: {previous['source']}\n"
                f"- 산출 방식: {previous['calculation_method']}"
            )

        # --------------------------------------------------
        # 1-2. 전년 동기 및 평균 비교
        # --------------------------------------------------
        if re.search(r"추이|흐름|시계열|변동 추이", question):
            history = get_metric_table_history(metric)

            if history.get("status") != "success":
                return history.get(
                    "message",
                    f"{metric} 시계열 데이터를 조회하지 못했습니다.",
                )

            rows = history["data"]

            lines = [
                f"**{metric} 시계열 조회 결과**",
                "",
                f"- 조회 기간: {rows[0]['period']} ~ {rows[-1]['period']}",
                f"- 데이터 개수: {history['count']}개",
                "",
                "| 기준 기간 | 조회값 |",
                "|---|---:|",
            ]

            for row in rows:
                lines.append(
                    f"| {row['period']} | "
                    f"{format_value(row['value'], row['unit'])} |"
                )

            valid_values = [
                row["value"]
                for row in rows
                if row["value"] is not None
            ]


            if valid_values:
                change = valid_values[-1] - valid_values[0]
                unit = rows[-1]["unit"]

                # 비율(%)의 차이는 퍼센트포인트(%p)로 표시
                change_unit = "%p" if unit == "%" else unit

                lines.extend([
                    "",
                    f"- 최초값: {format_value(rows[0]['value'], rows[0]['unit'])}",
                    f"- 최신값: {format_value(rows[-1]['value'], rows[-1]['unit'])}",
                ])

                lines.append(
                    f"- 전체 기간 변화: {change:+,.4f}{change_unit}"
                )


            lines.extend([
                "",
                f"- 데이터 출처: {rows[-1]['source']}",
                f"- 산출 방식: {rows[-1]['calculation_method']}",
            ])

            return "\n".join(lines)


        if is_comparison:
            year, month = map(
                int,
                latest["period"].split("."),
            )

            previous_period = f"{year - 1}.{month:02d}"

            previous = get_table_value(
                "푸른저축은행",
                previous_period,
            )

            average = get_table_value(
                "타 저축은행 평균",
                latest["period"],
            )

            lines = [
                f"**{metric} 비교 결과**",
                "",
                f"- 최신 기간 ({latest['period']}): "
                f"**{format_value(latest['value'], latest['unit'])}**",
            ]

            if previous.get("status") == "success":
                if (
                    latest["value"] is not None
                    and previous["value"] is not None
                ):
                    change = latest["value"] - previous["value"]

                    lines.extend([
                        f"- 전년 동기 ({previous['period']}): "
                        f"{format_value(previous['value'], previous['unit'])}",
                        f"- 전년 동기 대비 변화: **{change:+,.4f}%p**",
                    ])
                else:
                    lines.append("- 전년 동기 대비 변화: 계산할 수 없습니다.")
            else:
                lines.append(
                    f"- 전년 동기 ({previous_period}): 데이터 없음"
                )

            if average.get("status") == "success":
                if (
                    latest["value"] is not None
                    and average["value"] is not None
                ):
                    gap = latest["value"] - average["value"]

                    lines.extend([
                        f"- 타 저축은행 평균 ({average['period']}): "
                        f"{format_value(average['value'], average['unit'])}",
                        f"- 평균과의 차이: **{gap:+,.4f}%p**",
                    ])
                else:
                    lines.append("- 평균과의 차이: 계산할 수 없습니다.")

                if average.get("n_banks") is not None:
                    lines.append(
                        f"- 평균 산출 대상: "
                        f"{average['n_banks']}개 저축은행"
                    )
            else:
                lines.append("- 타 저축은행 평균: 해당 기간 데이터 없음")

            lines.extend([
                "",
                f"- 데이터 출처: {latest['source']}",
                f"- 산출 방식: {latest['calculation_method']}",
                "",
                "※ 수치의 차이는 확인할 수 있지만, 그 원인은 "
                "이 데이터만으로 단정할 수 없습니다.",
            ])

            return "\n".join(lines)

        # --------------------------------------------------
        # 1-3. metrics 최신 수치 단순 조회
        # --------------------------------------------------

        return (
            f"**{metric} 최신 조회 결과**\n\n"
            f"- 기준 기간: {latest['period']}\n"
            f"- 조회값: **{format_value(latest['value'], latest['unit'])}**\n"
            f"- 데이터 출처: {latest['source']}\n"
            f"- 산출 방식: {latest['calculation_method']}"
        )

    # ==================================================
    # 2. metrics에 지표 자체가 없으면 FISIS 검색
    # ==================================================

    search_result = search_indicators(question)

    if search_result["status"] == "not_found":
        return (
            "metrics와 FISIS 카탈로그에서 일치하는 지표를 찾지 못했습니다. "
            "지표 명칭이나 약어를 확인해 주세요."
        )

    if search_result["status"] == "ambiguous":
        candidates = search_result["candidates"]

        lines = [
            "여러 FISIS 지표가 검색되어 정확한 지표를 특정하기 어렵습니다.",
            "",
            "**조회 가능한 지표 후보**",
        ]

        for item in candidates:
            lines.append(
                f"- {item['category']} "
                f"(코드: {item['code']}, 단위: {item['unit']})"
            )

        lines.append("")
        lines.append("원하는 지표의 정확한 명칭을 알려주세요.")

        return "\n".join(lines)

    indicator = search_result["indicator"]

    # --------------------------------------------------
    # 2-0. metrics에 지표가 없을 때 FISIS 연도별 조회
    # --------------------------------------------------
    if requested_year is not None:
        months = (
            [requested_month]
            if requested_month is not None
            else [3, 6, 9, 12]
        )

        periods = [
            f"{requested_year}.{month:02d}"
            for month in months
        ]

        lines = [
            f"**{indicator.get('category', metric_search.get('metric', 'FISIS 지표'))} "
            f"{requested_year}년 조회 결과**",
            "",
            "| 기준 기간 | 조회값 | 데이터 출처 | 산출 방식 |",
            "|---|---:|---|---|",
        ]

        found_count = 0

        for period in periods:
            result = get_indicator_value(
                indicator,
                period=period,
            )

            if result.get("status") != "success":
                continue

            found_count += 1

            lines.append(
                f"| {result['period']} | "
                f"{format_value(result['value'], result['unit'])} | "
                f"FISIS | "
                f"{result.get('calculation_method') or '미제공'} |"
            )

        if found_count == 0:
            return (
                f"FISIS에서도 해당 지표의 {requested_year}년 "
                "데이터를 찾지 못했습니다."
            )

        return "\n".join(lines)

    # --------------------------------------------------
    # 2-1. FISIS 전년 동기 단순 조회
    # --------------------------------------------------

    if is_previous_year and not is_analysis:
        result = get_previous_year_value(indicator)

        if result.get("status") != "success":
            return result.get(
                "message",
                "전년 동기 지표를 조회하지 못했습니다.",
            )

        return (
            f"**{result['indicator']}의 전년 동기 수치입니다.**\n\n"
            f"- 기준 기간: {result['comparison_period']}\n"
            f"- 조회값: **{format_value(result['value'], result['unit'])}**\n"
            f"- 데이터 출처: {result['source']}\n"
            f"- 산출 방식: {result['calculation_method']}"
        )

    # --------------------------------------------------
    # 2-2. FISIS 평균 또는 전년 대비 비교
    # --------------------------------------------------

    if is_comparison:
        result = get_metric_comparison(indicator)

        if result.get("status") not in (
            "success",
            "partial_success",
        ):
            return "FISIS 지표 비교 데이터를 조회하지 못했습니다."

        latest = result["latest"]
        previous = result.get("previous_year") or {}
        average = result.get("average") or {}

        lines = [
            f"**{result.get('indicator', latest['indicator'])} 조회 결과**",
            "",
            f"- 최신 기간 ({latest['period']}): "
            f"**{format_value(latest['value'], latest['unit'])}**",
        ]

        if previous.get("status") == "success":
            lines.append(
                f"- 전년 동기 ({previous['period']}): "
                f"{format_value(previous['value'], previous['unit'])}"
            )

            change = result.get("year_over_year_change")

            if change is not None:
                lines.append(
                    f"- 전년 동기 대비 변화: **{change:+,.4f}%p**"
                )

        if average.get("status") == "success":
            lines.append(
                f"- 타 저축은행 평균 ({average['period']}): "
                f"{format_value(average['value'], average['unit'])}"
            )

            gap = result.get("average_gap")

            if gap is not None:
                lines.append(
                    f"- 평균과의 차이: **{gap:+,.4f}%p**"
                )

            if average.get("n_banks") is not None:
                lines.append(
                    f"- 평균 산출 대상: "
                    f"{average['n_banks']}개 저축은행"
                )

        lines.extend([
            "",
            f"- 데이터 출처: {latest['source']}",
            f"- 산출 방식: {latest['calculation_method']}",
            "",
            "※ 수치의 차이는 확인할 수 있지만, 그 원인은 "
            "이 데이터만으로 단정할 수 없습니다.",
        ])

        return "\n".join(lines)

    # --------------------------------------------------
    # 2-3. FISIS 최신 수치 단순 조회
    # --------------------------------------------------

    result = get_indicator_value(indicator)

    if result.get("status") != "success":
        return result.get(
            "message",
            "해당 FISIS 지표의 수치를 조회하지 못했습니다.",
        )

    return (
        f"**{result['indicator']} 최신 조회 결과**\n\n"
        f"- 기준 기간: {result['period']}\n"
        f"- 조회값: **{format_value(result['value'], result['unit'])}**\n"
        f"- 데이터 출처: {result['source']}\n"
        f"- 산출 방식: {result['calculation_method']}"
    )


def get_chart_id(question: str) -> str | None:
    """그래프 조회 의도가 있는 질문에 해당 그래프 ID를 반환한다."""

    q = re.sub(r"\s+", "", question.lower())

    # 그래프·추이 조회 의도가 있는 질문만 처리
    chart_intents = (
        "추이", "시계열", "변동", "흐름",
        "그래프", "차트", "그려", "보여줘",
        "비교해줘",
    )

    if not any(word in q for word in chart_intents):
        return None

    # 수익성
    if "roa" in q or "총자산순이익률" in q or "구조적이익률" in q:
        return "fin_roa"

    if "nim" in q or "순이자마진" in q:
        return "fin_nim"

    # 유동성
    if "유동성비율" in q or "유동성" in q:
        return "fin_liq"

    if "예대율" in q or "대출금예금비율" in q:
        return "fin_ldr"

    # 자산건전성
    if "부동산담보대출비중" in q or "부동산담보대출" in q:
        return "fin_reloan"

    if "담보보증대출비중" in q or "담보·보증대출" in q or "담보대출비중" in q:
        return "fin_secured"

    if "고정이하여신비율" in q or "npl" in q:
        return "fin_npl"

    if "손실위험도가중여신비율" in q:
        return "fin_loss"

    # 자본적정성
    if "bis" in q or "자기자본비율" in q:
        return "fin_bis"

    return None


def answer(question: str, page: str) -> Answer:
    """금융용어 RAG와 metrics 우선 지표 조회 및 FISIS 조회를 통합한다."""

    try:
        # 1. 수치 조회 의도가 있는 질문
        if is_metric_question(question):
            result = metric_answer(question)

            if result:
                chart_id = get_chart_id(question)

                return Answer(
                    text=result,
                    pages=[],
                    related=[],
                    chart_id=chart_id,
                )

        # 2. 나머지 질문은 기존 금융용어 RAG 사용
        from chatbot_core.generator import generate_answer

        result = generate_answer(question)

        answer_text = result.get(
            "answer",
            "답변을 생성하지 못했습니다.",
        )

        sources = result.get("sources", [])

        if sources:
            source_lines = []

            for source in sources:
                if isinstance(source, dict):
                    term = source.get("term", "")
                    name = source.get("source", "")

                    label = " - ".join(
                        str(x) for x in (term, name) if x
                    )

                    if label:
                        source_lines.append(f"- {label}")

            if source_lines:
                answer_text += "\n\n**참고 자료**\n"
                answer_text += "\n".join(source_lines)

        return Answer(
            text=answer_text,
            pages=[],
            related=[],
        )

    except Exception as e:
        return Answer(
            text=(
                "챗봇 처리 중 오류가 발생했습니다.\n\n"
                f"오류 내용: {e}"
            ),
            pages=[],
            related=[],
        )
