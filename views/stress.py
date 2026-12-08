"""⚡ 위기상황분석 — 과거 위기가 다시 오면 버틸 수 있나? (전략 적용 전후 비교)"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import data, headline, model, ui

# ---- 페이지 공통 스타일 (상단 헤더 구분 · 조작부 · 지표 카드 · 분석 카드 · 차트 모서리) ----
st.markdown(
    """
    <style>
    /* 상단 페이지 제목 영역 분리 (얇은 하단 구분선) */
    .st-key-st_header {
        border-bottom: 1px solid #CBD5E1;
        padding-bottom: 12px;
        margin-bottom: 18px;
    }

    /* 상단: 시나리오·전략 선택 하늘색 둥근 상자 */
    .st-key-top_hero_block {
        background-color: #DEECF7;
        border: 1px solid #BCD5EE;
        border-radius: 18px;
        padding: 18px 22px 14px 22px;
        margin-top: 4px;
        margin-bottom: 18px;
    }

    /* 조작부 라벨 글씨만 볼드 처리 */
    .st-key-top_hero_block [data-testid="stWidgetLabel"] p,
    .st-key-top_hero_block [data-testid="stCheckbox"] p {
        font-weight: 700 !important;
        color: #0F2744 !important;
    }

    /* 상자 바깥 KPI 카드 3개 */
    [data-testid="stMetric"] {
        background-color: #FFFFFF;
        border-radius: 14px;
    }

    /* 중간·하단 분석 카드 */
    .st-key-card_path,
    .st-key-card_dumbbell,
    .st-key-card_past {
        background-color: #F8FAFC;
        border-color: #CBD5E1 !important;
        border-radius: 16px;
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

# ---- 맨 위 페이지 헤더 (구분선으로 본문과 분리) ----
base_q = data.stress_start()
with st.container(key="st_header"):
    ui.page_header(
        "위기상황분석",
        f"{base_q} 재무 상태에 과거의 위기 상황을 재현하여 3년간 BIS 비율 경로를 확인합니다. "
        "전략 적용을 켜면 같은 위기 충격에서 전략 효과를 비교합니다.",
        question=headline.QUESTIONS["위기상황분석"],
    )

presets = model.presets()
CHART = {"width": "stretch", "config": {"displayModeBar": False}}

# ---- 상단 조작부 (하늘색 둥근 상자 안) ----
with st.container(key="top_hero_block"):
    saved = st.session_state.get("strategy")
    custom = saved and saved["name"] not in presets
    options = [n for n in presets if n != "현상 유지"] + (["시뮬레이터 설정값"] if custom else [])

    c1, c2, c3 = st.columns([1.2, 0.7, 1.5], vertical_alignment="bottom")
    sc = (
        c1.segmented_control("**시나리오**", data.SCENARIOS, default=data.SCENARIOS[0], key="st_sc")
        or data.SCENARIOS[0]
    )
    with c2:
        apply = st.toggle("**전략 적용**", value=False, key="st_apply")
    pick_default = saved["name"] if saved and saved["name"] in options else "중기 위험자산 정상화"
    pick = c3.selectbox(
        "**비교할 전략**",
        options,
        index=options.index(pick_default),
        key="st_pick",
        disabled=not apply,
        help="전략 시뮬레이터에서 고른 전략이 기본으로 선택됩니다.",
    )
    strategy = model.Strategy(**saved) if pick == "시뮬레이터 설정값" else presets[pick]

    st.caption(f"**{sc}** — {data.SHOCK_DESC[sc]} ({data.shock_span(sc)} 업계 변화폭)")

# ---- 핵심 지표 3개 (상자 바깥) ----
base = model.stress_summary(sc)
after = model.stress_summary(sc, strategy) if apply else None
cur = after or base

k = st.columns(3, gap="medium")
k[0].metric(
    "기간 중 최저 BIS 비율",
    f"{cur['low']:.2f}%",
    f"{cur['low'] - base['low']:+.2f}%p 전략 효과" if apply else f"{cur['low_q']} 도달",
    border=True,
    delta_color="normal" if apply else "off",
    height="stretch",
)
k[1].metric(
    "출발 대비 하락폭",
    f"{cur['drop']:+.2f}%p",
    f"출발 BIS 비율 {cur['start']:.2f}%",
    delta_color="off",
    border=True,
    height="stretch",
)
k[2].metric("3년 누적 순이익", ui.eok(cur["cum_ni"]), border=True, height="stretch")

# ---- 메인 차트 2개 (좌: BIS 경로 / 우: 전략별 비교) ----
steps = data.stress_steps(sc)
xlab = [f"{steps.projected_period[0]} (출발)"] + [
    f"{q}<br><sub>{p} 충격</sub>" for q, p in zip(steps.projected_period[1:], steps.shock_period[1:], strict=True)
]
left, right = st.columns([1.35, 1], gap="medium")

with left, st.container(border=True, height="stretch", key="card_path"):
    st.markdown(f"**{sc} 시 BIS 비율 경로**")
    fig = go.Figure()
    pb = model.stress_path(sc)
    fig.add_scatter(
        x=xlab,
        y=pb.bis,
        name="현상 유지",
        mode="lines+markers",
        line=dict(color=ui.C_BENCH, width=2.5),
        hovertemplate="%{y:.2f}%",
    )
    ys = [pb.bis]
    if apply:
        pa = model.stress_path(sc, strategy)
        fig.add_scatter(
            x=xlab,
            y=pa.bis,
            name=f"전략: {strategy.name}",
            mode="lines+markers",
            line=dict(color=ui.C_AFTER, width=3),
            hovertemplate="%{y:.2f}%",
            fill="tonexty",
            fillcolor="rgba(13,148,136,0.08)",
        )
        ys.append(pa.bis)
    lo, hi = min(float(y.min()) for y in ys), max(float(y.max()) for y in ys)
    pad = (hi - lo) * 0.12 + 0.5
    fig.update_yaxes(ticksuffix="%", range=[lo - pad, hi + pad])
    st.plotly_chart(ui.layout(fig, 340), key="st_path_chart", **CHART)

with right, st.container(border=True, height="stretch", key="card_dumbbell"):
    st.markdown("**전략별 최저 BIS 비율 비교** (두 시나리오)")
    tb = pd.DataFrame(
        [{"전략": n, **{s_: model.stress_summary(s_, s)["low"] for s_ in data.SCENARIOS}} for n, s in presets.items()]
    )
    fig = go.Figure()
    for _, r in tb.iterrows():
        fig.add_scatter(
            x=[r[s_] for s_ in data.SCENARIOS],
            y=[r["전략"]] * len(data.SCENARIOS),
            mode="lines",
            line=dict(color="#E2E8F0", width=6),
            showlegend=False,
            hoverinfo="skip",
        )
    for s_ in data.SCENARIOS:
        fig.add_scatter(
            x=tb[s_],
            y=tb["전략"],
            mode="markers",
            name=s_,
            marker=dict(size=12, color=ui.C_SCENARIO[s_]),
            hovertemplate="%{x:.2f}%",
        )
    fig.update_yaxes(autorange="reversed", type="category")
    fig.update_xaxes(ticksuffix="%")
    fig = ui.layout(fig, 340)
    fig.update_layout(hovermode="closest")
    st.plotly_chart(fig, key="st_dumbbell_chart", **CHART)

# ---- 핵심 결론 (메인 차트 바로 아래 배치) ----
past = model.past_compare(sc)
ui.conclusion(headline.stress(sc, base, after, strategy if apply else None, past))

# ---- 심화 비교: 기준 시점별 BIS 하락폭 ----
with st.container(border=True, key="card_past"):
    st.markdown(f"**기준 시점별 BIS 비율 하락폭** — {sc} (같은 충격 · 3년 중 최저 BIS 비율 − 출발 BIS 비율)")
    st.markdown(ui.past_drop_bars(past), unsafe_allow_html=True)
    st.caption(
        "같은 위기 충격(업계 변화폭)을 각 시점의 재무 상태에 적용한 결과입니다. "
        "충격 전 반기 세전 ROA는 충격을 이익으로 흡수할 체력입니다."
    )

with st.expander("시나리오별 충격 변수 경로 보기 (업계 변화폭 적용 후 비율, 반기 %)"):
    df = pd.DataFrame(
        {name: data.stress_item(item, sc).to_numpy() for item, name in data.RATE_ITEMS.items()},
        index=list(steps.projected_period),
    ).T
    st.dataframe(df.style.format("{:.3f}"), width="stretch")

ui.source("출처: 위기상황분석 (DART · FISIS)")
