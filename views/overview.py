"""🏠 통합 — 기업 소개, 핵심 지표, 분석 결과(위기상황분석 · 원인 분석 · 전략)와 결론을 한 화면에."""

import streamlit as st

from core import data, headline, summary, ui

# ---- 상단 블록 & 하단 3개 분석 카드 & 그래프 모서리 스타일 ----
st.markdown(
    """
    <style>
    /* 첫 번째('통합') 페이지일 때만 전체 화면 그라데이션 적용 (상단 스카이블루 → 하단 화이트) */
    .stApp:has(.st-key-ov_header),
    .stApp:has(.st-key-ov_header) [data-testid="stAppViewContainer"] {
        background: linear-gradient(180deg, #C2D6F0 0%, #E4EEFB 36%, #FAFBFD 72%, #FFFFFF 100%);
    }
    .stApp:has(.st-key-ov_header) [data-testid="stMain"],
    .stApp:has(.st-key-ov_header) [data-testid="stHeader"] {
        background-color: transparent;
    }

    /* 상단 페이지 제목 영역 분리 (얇은 하단 구분선) */
    .st-key-ov_header {
        border-bottom: 1px solid #B0C3DA;
        padding-bottom: 10px;
        margin-bottom: 18px;
    }

    /* 상단 */
    .st-key-top_hero_block {
        background-color: #1A4473;
        border: 1px solid #1A4473;
        border-radius: 24px;
        padding: 24px 24px 28px 24px;
        margin-top: 4px;
        margin-bottom: 24px;
    }

    /* 상단 박스 안 기업 소개(푸른저축은행 이름 · 설명) 글씨 하얀색 */
    .st-key-intro_white_text,
    .st-key-intro_white_text [data-testid="stMarkdownContainer"],
    .st-key-intro_white_text h1,
    .st-key-intro_white_text h2,
    .st-key-intro_white_text h3,
    .st-key-intro_white_text p,
    .st-key-intro_white_text strong,
    .st-key-intro_white_text div:not([style*="background"]):not([class*="tag"]):not([class*="badge"]):not([class*="chip"]):not([class*="pill"]),
    .st-key-intro_white_text span:not([style*="background"]):not([class*="tag"]):not([class*="badge"]):not([class*="chip"]):not([class*="pill"]) {
        color: #FFFFFF !important;
    }

    /* 남색 상자 안 '무엇이 문제인가?' 박스 — 톤온톤 딥네이비 인셋 바 */
    .st-key-top_hero_block .page-qa {
        background-color: #123154;
        border: 1px solid rgba(147, 197, 253, 0.22);
        border-radius: 12px;
        padding: 14px 18px;
        margin: -1.1rem 0 1.35rem 0;
    }
    .st-key-top_hero_block .page-q {
        display: inline-block;
        background: rgba(96, 165, 250, 0.18);
        color: #BFDBFE;
        font-size: 0.76rem;
        font-weight: 700;
        padding: 2px 9px;
        border-radius: 999px;
        margin-bottom: 6px;
    }
    .st-key-top_hero_block .page-a {
        color: #F8FAFC;
        font-size: 1.0rem;
        font-weight: 500;
        line-height: 1.58;
    }
    .st-key-top_hero_block .page-a b {
        color: #93C5FD;
        font-weight: 700;
    }

    /* 상단 박스 안 KPI 카드 5개 */
    .st-key-top_hero_block [data-testid="stMetric"] {
        background-color: #FFFFFF;
        border-radius: 12px;
    }

    /* 하단 3개 분석 카드 */
    .st-key-panel_stress,
    .st-key-panel_cause,
    .st-key-panel_strategy {
        background-color: #EBEBF0;
        border-color: #BDBDBD !important;
        border-radius: 16px;
    }

    /* 그래프 흰색 박스 모서리 둥글게 마감 */
    [data-testid="stPlotlyChart"],
    [data-testid="stPlotlyChart"] > div,
    [data-testid="stPlotlyChart"] .js-plotly-plot,
    [data-testid="stPlotlyChart"] .plot-container {
        border-radius: 14px !important;
        overflow: hidden !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---- 맨 위 페이지 헤더 (구분선으로 본문과 분리) ----
with st.container(key="ov_header"):
    ui.page_header("통합", "푸른저축은행의 건전성 현황과 위기 진단·원인 분해·자본 회복 전략을 한 화면에 요약합니다.")

# ---- 로고 ~ 핵심 지표 영역 (#1A4473 둥근 상자) ----
with st.container(key="top_hero_block"):
    with st.container(key="intro_white_text"):
        ui.company_intro(summary.INTRO_TAGS, summary.INTRO_TEXT)
    ui.problem_box(headline.QUESTIONS["통합"], headline.MAIN_PROBLEM)  # 메인 문제 — 기업 소개 아래

    # ---- KPI 카드 5개 (26년 6월 표시) ----
    for col, k in zip(st.columns(len(summary.KPIS)), summary.kpis(), strict=True):
        col.metric(
            f"{k['label']} (26년 6월)",
            k["value"],
            k["delta"],
            delta_color=k["color"],
            border=True,
        )

CHART = {"width": "stretch", "config": {"displayModeBar": False}}
a, b, c = st.columns(3, gap="medium")

# ---- 위기상황분석 ----
with a, st.container(border=True, height="stretch", key="panel_stress"):
    ui.panel_head("위기상황분석", "위기가 오면 BIS 비율은 얼마나 떨어지나?")
    cards, fig, text = summary.stress()
    for col, r in zip(st.columns(len(cards)), cards, strict=True):
        col.markdown(f'<div class="low-box"><span class="lb-name">{r["name"]} 최저</span>'
                     f'<span class="lb-val" style="color:{r["color"]}">{r["low"]:.2f}%</span>'
                     f'<span class="lb-sub">출발 대비 {r["drop"]:+.2f}%p · {r["low_q"]}</span></div>',
                     unsafe_allow_html=True)  # fmt: skip
    st.markdown('<div style="margin-top: 20px;"></div>', unsafe_allow_html=True)
    st.plotly_chart(fig, key="ov_stress", **CHART)
    ui.insight(text)
    st.page_link("views/stress.py", label="위기상황분석에서 자세히 보기 →")

# ---- 원인 분석 ----
with b, st.container(border=True, height="stretch", key="panel_cause"):
    ui.panel_head("원인 분석", "BIS 비율은 왜 내려왔나?")
    h, fig, text = summary.cause()

    # 수치 라벨(-6.88%p 등)이 왼쪽 항목명과 겹치지 않도록 X축 범위 확장
    xs = [float(v) for tr in fig.data if getattr(tr, "x", None) is not None for v in tr.x if v is not None]
    if xs:
        x_min, x_max = min(xs), max(xs)
        span = max(x_max - x_min, 1.0)
        fig.update_xaxes(range=[x_min - span * 0.45, x_max + span * 0.35])
    fig.update_yaxes(automargin=True)

    st.markdown(f'<div class="big-row"><span class="big">{h["dbis"]:+.2f}%p</span><span class="big-sub">BIS 비율 {h["t0"]:.2f}% → '
                f'{h["t1"]:.2f}% ({h["q0"]} → {h["q1"]}) · 업계 {h["bench"]:+.2f}%p</span></div>'
                '<div style="margin-top: 20px;"><div class="muted">누적 기여도 큰 항목 4개 (%p)</div>', unsafe_allow_html=True)  # fmt: skip
    st.plotly_chart(fig, key="ov_cause", **CHART)
    ui.insight(text)
    st.page_link("views/drivers.py", label="원인 분석에서 자세히 보기 →")

# ---- 전략 ----
with c, st.container(border=True, height="stretch", key="panel_strategy"):
    ui.panel_head("전략 시뮬레이터", "무엇을 하면 회복되나?")
    base, rows, fig, text = summary.strategy()
    html = (f'<div class="strat head"><span>전략</span><span>평상시 목표 BIS 비율<br>현상 유지 {base["normal"]:.2f}%</span>'
            f'<span>위기 시 최저 BIS 비율<br>현상 유지 {base["low"]:.2f}%</span></div>')  # fmt: skip
    for r in rows:
        html += (f'<div class="strat row"><div style="display:flex;flex-direction:column;gap:2px">'
                 f'<span class="s-sol">{r["solution"]}</span><span class="s-name" style="color:{r["color"]}">{r["name"]}</span>'
                 f'<span class="s-how">{r["how"]}</span></div>'
                 f'<div style="display:flex;flex-direction:column"><span class="s-val">{r["normal"]:.2f}%</span>'
                 f'<span class="s-d">{r["normal"] - base["normal"]:+.2f}%p</span></div>'
                 f'<div style="display:flex;flex-direction:column"><span class="s-val">{r["low"]:.2f}%</span>'
                 f'<span class="s-d">{r["low"] - base["low"]:+.2f}%p</span></div></div>')  # fmt: skip
    st.markdown(html + f'<div class="muted" style="margin-top:6px">{base["scenario"]} 시 BIS 비율 경로</div>',
                unsafe_allow_html=True)  # fmt: skip
    st.plotly_chart(fig, key="ov_strategy", **CHART)
    ui.insight(text)
    st.page_link("views/simulator.py", label="전략 시뮬레이터에서 조정해 보기 →")

# ---- 결론 (맨 아래) ----
ui.conclusion(summary.conclusion(base, rows), f"한국신용평가 — {summary.KIS_LINE} ({data.KIS_SOURCE.split('(')[-1]}")
