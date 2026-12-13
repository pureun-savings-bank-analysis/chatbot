"""📈 재무 지표 — 지금 보이는 이상 신호와 영역별 추이."""

import streamlit as st

from core import data, fin, headline, ui

# ---- 상단 블록 & 내부 카드 & 헤더 구분 스타일 ----
st.markdown(
    """
    <style>
    /* 상단 페이지 제목 영역 분리 (얇은 하단 구분선) */
    .st-key-fin_header {
        border-bottom: 1px solid #CBD5E1;
        padding-bottom: 12px;
        margin-bottom: 18px;
    }

    /* 상단 연회색 둥근 상자 */
    .st-key-top_hero_block {
        background-color: #EBEBF0;
        border: 1px solid #BDBDBD;
        border-radius: 24px;
        padding: 24px 24px 28px 24px;
        margin-top: 4px;
        margin-bottom: 24px;
    }
    /* 상자 안의 이상 신호 카드 4개 (흰색 배경) */
    .st-key-sig_card_0,
    .st-key-sig_card_1,
    .st-key-sig_card_2,
    .st-key-sig_card_3 {
        background-color: #FFFFFF;
        border-radius: 14px;
    }

    /* 그래프 모서리 둥글게 마감 */
    [data-testid="stPlotlyChart"],
    [data-testid="stPlotlyChart"] > div,
    [data-testid="stPlotlyChart"] .js-plotly-plot,
    [data-testid="stPlotlyChart"] .plot-container {
        border-radius: 12px !important;
        overflow: hidden !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _apply_trace_color(trace, color: str, fill_rgba: str) -> None:
    if hasattr(trace, "line") and trace.line is not None:
        trace.line.color = color
    if hasattr(trace, "marker") and trace.marker is not None:
        trace.marker.color = color
    if getattr(trace, "fillcolor", None):
        trace.fillcolor = fill_rgba


def _style_signal_fig(fig, idx: int) -> None:
    """첫 번째 카드: 앞선(ROA)=빨강, 뒤선(구조적이익률)=주황 / 나머지 카드: 전체 빨강."""
    red, red_fill = "#DC2626", "rgba(220, 38, 38, 0.12)"
    orange, orange_fill = "#FFBB00", "rgba(234, 88, 12, 0.12)"

    if idx == 0:
        line_traces = [t for t in fig.data if t.y is not None and len(t.y) > 1]
        point_traces = [t for t in fig.data if t.y is not None and len(t.y) == 1]
        if len(line_traces) >= 2:
            # 끝값이 낮은 선(ROA) = 빨강, 끝값이 높은 선(구조적이익률) = 주황
            low_line, high_line = sorted(line_traces[:2], key=lambda t: float(t.y[-1]))
            _apply_trace_color(low_line, red, red_fill)
            _apply_trace_color(high_line, orange, orange_fill)

            low_end, high_end = float(low_line.y[-1]), float(high_line.y[-1])
            for pt in point_traces:
                val = float(pt.y[0])
                if abs(val - low_end) <= abs(val - high_end):
                    _apply_trace_color(pt, red, red_fill)
                else:
                    _apply_trace_color(pt, orange, orange_fill)
            return

    for trace in fig.data:
        line_color = getattr(getattr(trace, "line", None), "color", None)
        marker_color = getattr(getattr(trace, "marker", None), "color", None)
        if line_color != ui.C_BENCH and marker_color != ui.C_BENCH:
            _apply_trace_color(trace, red, red_fill)


# ---- 맨 위 페이지 헤더 (구분선으로 본문과 분리) ----
with st.container(key="fin_header"):
    ui.page_header(
        "재무 지표",
        f"수익성 · 유동성 · 자산건전성 · 자본적정성 네 영역의 {data.quarters()[0]} ~ {data.latest()} 분기 추이를 확인합니다.",
        question=headline.QUESTIONS["재무 지표"],
    )

PAGE_PATH = {"원인 분석": "views/drivers.py", "위기상황분석": "views/stress.py"}
CHART = {"width": "stretch", "config": {"displayModeBar": False}}

# ---- 상단: 이상 신호 4개 (연회색 상자 안) ----
with st.container(key="top_hero_block"):
    for i, (col, sig) in enumerate(zip(st.columns(4, gap="small"), fin.signals(), strict=True)):
        with col, st.container(border=True, height="stretch", key=f"sig_card_{i}"):
            st.markdown(f'<div class="sig-area">{sig.area}</div><div class="sig-title">{sig.title}</div>'
                        f'<div class="sig-big">{sig.big}</div><div class="sig-sub">{sig.sub}</div>',
                        unsafe_allow_html=True)  # fmt: skip
            _style_signal_fig(sig.fig, i)
            st.plotly_chart(sig.fig, key=f"sig_{i}", **CHART)
            if sig.pages:  # 다른 페이지로 이어지는 카드만 링크를 둔다
                with st.container(horizontal=True, gap="small", vertical_alignment="center", key=f"sigl_{i}"):
                    for title in sig.pages:
                        st.page_link(PAGE_PATH[title], label=f"{title} →")

ui.conclusion(headline.financials())  # 페이지 질문에 대한 답 (기존 '주요 현황')
st.caption("출처: DART · FISIS · 진한 선 = 푸른저축은행, 회색 선 = 업계 평균")



def card(title: str, sub: str, fig, text: str, key: str, legend: str = "") -> None:
    """지표 카드 — 제목 · 설명 · 차트 · 인사이트 상자."""
    is_highlighted = st.session_state.get("highlight_chart_id") == key

    if is_highlighted:
        st.markdown(
            f"""
            <style>
            .st-key-chart_card_{key} {{
                outline: 2px solid var(--primary-color);
                outline-offset: 3px;
                border-radius: 12px;
            }}
            </style>
            """,
            unsafe_allow_html=True,
        )

    with st.container(
        border=True,
        height="stretch",
        key=f"chart_card_{key}",
    ):
        ui.card_head(title, sub)
        if legend:
            st.markdown(legend, unsafe_allow_html=True)
        st.plotly_chart(fig, key=key, **CHART)
        ui.insight(text)



# ---- 영역별 탭 ----
tab_names = ["수익성", "유동성", "자산건전성", "자본적정성", "영역 간 연결"]

selected_tab = st.segmented_control(
    "재무 분석 영역",
    options=tab_names,
    key="financials_selected_tab",
    label_visibility="collapsed",
    default="수익성",
)

if selected_tab is None:
    selected_tab = "수익성"
if selected_tab == "수익성":
    a, b = st.columns([1.65, 1], gap="medium")
    with a:
        card("ROA vs 구조적이익률", "단위 % · 붉은 띠 = ROA가 구조적이익률보다 낮은 구간, 청록 띠 = 더 높았던 구간",
             *fin.roa_band(), key="fin_roa")  # fmt: skip
    with b:
        card("순이자마진(NIM)", "단위 %", *fin.nim(), key="fin_nim")
    # 이익 체력 분해 — 위 추이 차트의 최신 시점을 단계별로 (ROA vs 구조적이익률 아래, 같은 너비)
    a, _ = st.columns([1.65, 1], gap="medium")
    with a, st.container(border=True, height="stretch"):
        title, bars, text = fin.profit_breakdown()
        ui.card_head(title, "단위 % · 반기 · 세전 · 총자산 대비")
        st.markdown(bars, unsafe_allow_html=True)
        ui.insight(text)

elif selected_tab == "유동성":
    a, b = st.columns([1.15, 1], gap="medium")
    with a:
        card("유동성비율 — 연도 × 분기", "단위 % · 진할수록 높음", *fin.liquidity_heatmap(),
             key="fin_liq")  # fmt: skip
    with b:
        card("예대율", f"단위 % · 점선 = 규제 한도 {fin.LDR_LIMIT:g}%", *fin.ldr(), key="fin_ldr")

elif selected_tab == "자산건전성":
    # 원인(대출 편중)을 먼저 보고 결과(부실)를 이어 본다
    a, b = st.columns(2, gap="medium")
    with a:
        card("부동산담보대출 비중", "단위 % · 대출금 합계 대비 · 진한 선 = 푸른저축은행, 회색 선 = 업계 평균",
             *fin.re_loan_share(), key="fin_reloan")  # fmt: skip
    with b:
        card("담보·보증대출 비중", "단위 % · 대출금 합계 대비 · 담보대출 + 보증대출", *fin.secured_share(),
             key="fin_secured")  # fmt: skip
    a, b = st.columns(2, gap="medium")
    with a:
        q0, q1 = data.SHADES["부실채권 매각·상각"]
        card("고정이하여신비율 업계 격차",
             f"푸른 − 업계 평균, %p · 노란 음영 = {q0}~{q1[-2:]} 부실채권 매각·상각",
             *fin.npl_gap(), key="fin_npl",
             legend='<div class="legend-row"><span style="display:inline-block;width:10px;height:10px;background:#2563EB;border-radius:2px">'
                    '</span>업계보다 유리<span style="display:inline-block;margin-left:12px;width:10px;height:10px;background:#EA580C;'
                    'border-radius:2px"></span>업계보다 불리</div>')  # fmt: skip
    with b:
        card("손실위험도가중여신비율", "단위 % · 점선 = 업계 평균", *fin.loss_risk(), key="fin_loss")

elif selected_tab == "자본적정성":
    card("BIS 자기자본비율", "단위 % · 점선 = 업계 평균 · 굵은 구간 = 연속 하락", *fin.bis(), key="fin_bis")

elif selected_tab == "영역 간 연결":
    a, b = st.columns([1.3, 1], gap="medium")
    t0, t1_ = fin.compare_points()
    with a:
        card(f"{fin.PHASES[0]} vs {fin.PHASES[1]}",
             f"같은 {int(t1_[-2:])}월끼리 비교 ({t0} → {t1_})",
             *fin.compare(), key="fin_cmp", legend=fin.compare_legend())  # fmt: skip
    with b:
        card("연체율 vs ROA",
             "위 = ROA (회색 점선 = 구조적이익률), 아래 = 연체율",
             *fin.roa_delinquency(), key="fin_dlq")  # fmt: skip

ui.source("출처: DART · FISIS")
