"""🔍 원인 분석 — BIS 비율은 왜 변했나? (자기자본 · 위험가중자산 기여도 분해)

누적과 반기별은 같은 화면 구성(워터폴 · 타 저축은행 비교 · 요약 지표 4개 · 결론)을 쓰고, 보는 구간만 바뀐다.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import data, headline, ui

# ---- 상단 헤더 구분 & 구간 선택 상자 스타일 ----
st.markdown(
    """
    <style>
    /* 상단 페이지 제목 영역 분리 (얇은 하단 구분선) */
    .st-key-drv_header {
        border-bottom: 1px solid #CBD5E1;
        padding-bottom: 12px;
        margin-bottom: 18px;
    }

    .st-key-drv_control_box {
        background-color: #DEECF7;
        border: 1px solid #BCD5EE;
        border-radius: 18px;
        padding: 16px 20px 18px 20px;
        margin-top: 4px;
        margin-bottom: 18px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---- 맨 위 페이지 헤더 (구분선으로 본문과 분리) ----
with st.container(key="drv_header"):
    ui.page_header("원인 분석", "BIS 비율 변동을 분자(자기자본 항목)와 분모(위험가중자산 항목)의 기여도로 분해합니다. ",
                   question=headline.QUESTIONS["원인 분석"])  # fmt: skip

LABEL = data.contrib_labels()
ITEMS = data.CONTRIB_ITEMS
w = data.contrib_wide()
cum = w[w.period_type == "누적"].set_index("entity")
half_all = w[w.period_type == "반기"]
half = half_all[half_all.entity == data.COMPANY].set_index("period_label")
half_b = half_all[half_all.entity == data.BENCH].set_index("period_label")
c0, c1_ = cum.loc[data.COMPANY, "period_start"], cum.loc[data.COMPANY, "period_end"]
CUM = f"누적 ({c0} → {c1_})"


def items_of(row: pd.Series) -> tuple[list[str], list[float]]:
    """워터폴용 항목 — 0 인 항목은 빼고, 합계와 ΔBIS 비율 차이(반올림)는 따로 표시."""
    labels, vals = [], []
    for c in ITEMS:
        if pd.notna(row[c]) and abs(row[c]) > 0.0005:
            labels.append(LABEL[c])
            vals.append(float(row[c]))
    resid = row["dbis"] - row["total_rwa"] - row["total_capital"]
    if abs(resid) > 0.006:
        labels.append("교차·반올림")
        vals.append(float(resid))
    return labels, vals


def vs(v: float) -> str:
    return f"{data.BENCH} {v:+.2f}%p"


# ---- 구간 선택 (상자 안) ----
with st.container(key="drv_control_box"):
    c1, c2 = st.columns([1, 1.2])
    mode = c1.segmented_control("**분석 구간**", [CUM, "반기별"], default=CUM, key="drv_mode") or CUM
    if mode == CUM:
        p, b = cum.loc[data.COMPANY], cum.loc[data.BENCH]
        span = f"{c0} → {c1_}"
    else:
        labels_half = list(half.index)
        pick = c2.selectbox("반기 선택", labels_half, index=len(labels_half) - 2, key="drv_half")
        p, b = half.loc[pick], half_b.loc[pick]
        span = f"{pick} ({p.period_start} → {p.period_end})"

# ---- 워터폴 · 타 저축은행 비교 ----
left, right = st.columns([1.3, 1], gap="large")
with left, st.container(border=True):
    st.markdown(f"**{data.COMPANY} BIS 비율 기여도** — {span}")
    labels, vals = items_of(p)
    st.plotly_chart(ui.waterfall(labels, vals, p.period_start, p.bis_t0, p.period_end, height=420), width="stretch")

with right, st.container(border=True):
    st.markdown(f"**{data.BENCH}과 비교** (기여도, %p) — {span}")
    fig = go.Figure()
    names = [LABEL[c] for c in ITEMS]
    fig.add_bar(y=names, x=[p[c] for c in ITEMS], name=data.COMPANY, orientation="h", marker_color=ui.C_COMPANY,
                hovertemplate="%{x:+.3f}%p")  # fmt: skip
    fig.add_bar(y=names, x=[b[c] for c in ITEMS], name=data.BENCH, orientation="h", marker_color=ui.C_BENCH,
                hovertemplate="%{x:+.3f}%p")  # fmt: skip
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(ticksuffix="%p")
    fig = ui.layout(fig, 420)
    fig.update_layout(barmode="group", hovermode="y unified")
    fig.update_xaxes(type="linear")
    st.plotly_chart(fig, width="stretch")

# ---- 요약 지표 4개 (마지막 = 선택 구간에서 기여도 절댓값이 가장 큰 항목) ----
top = max(data.CONTRIB_VARS, key=lambda c: abs(p[c]) if pd.notna(p[c]) else -1)
k = st.columns(4)
KPI = [("BIS 비율 변동", "dbis"), ("위험가중자산 기여 (분모)", "total_rwa"), ("자기자본 기여 (분자)", "total_capital")]
for col, (label, code) in zip(k[:3], KPI, strict=True):
    col.metric(label, f"{p[code]:+.2f}%p", vs(b[code]), delta_color="off", delta_arrow="off", border=True,
               height="stretch")  # fmt: skip
k[3].metric(f"최고 기여 항목 — **{LABEL[top]}**", f"{p[top]:+.2f}%p", vs(b[top]), delta_color="off", delta_arrow="off",
            border=True, height="stretch")  # fmt: skip

# ---- 결론 (선택 구간에 맞춰 자동 작성 — 페이지 질문에 대한 답) ----
ui.conclusion(headline.drivers(p, b, span))

# ---- 반기별 기여 패턴 (히트맵) — 어떤 항목이 반복해서 BIS를 낮췄나 ----
# 행 순서: 분모(RWA) 4개 · 분자(자기자본) 5개. 잔차는 수집 항목으로 설명되지 않는 부분이라 뺀다 (아래 기여도 표에는 있음).
HEAT_GROUPS = [
    ("분모 · 위험가중자산", ["rwa_4", "rwa_6", "rwa_5", "rwa_3"]),
    ("분자 · 자기자본", ["cap_retained", "cap_deduction", "sup_allowance", "cap_paidin", "sup_valuation"]),
]
with st.expander("반기별 기여 패턴 보기"):
    st.markdown(f"**반기별 BIS 비율 기여도** — {data.COMPANY} (%p)")
    st.markdown(ui.heatmap_legend(), unsafe_allow_html=True)
    rows = half.reset_index().sort_values("period_end")
    st.markdown(ui.contrib_heatmap(rows, HEAT_GROUPS, LABEL), unsafe_allow_html=True)
    st.caption("값 = 해당 반기 BIS 비율 변동에 대한 각 항목의 기여(%p).")

# ---- 참고: 기여도 표 ----
with st.expander("기여도 표 보기"):
    order = ["bis_t0", "bis_t1", "dbis", *ITEMS, "total_capital", "total_rwa", "check_error"]
    t = pd.DataFrame({data.COMPANY: p[order], data.BENCH: b[order]}).astype(float)
    t.index = [LABEL[c] for c in order]
    st.dataframe(t.style.format("{:+.3f}"), width="stretch")
    st.caption("RWA 항목 가중치: 무위험 · 예적금담보 0% · 저위험 예치 20% · 부동산담보대출 · 기타 잔여대출 · "
               "기타 유가증권·유형자산 100%. "
               "자본 잔차 · RWA 잔차는 수집 항목으로 설명되지 않는 부분입니다.")  # fmt: skip

ui.source("출처: BIS 비율 기여도 분해 (누적 · 반기) · DART · FISIS")
