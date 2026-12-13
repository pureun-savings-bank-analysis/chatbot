"""재무 지표 페이지 재료 — 상단 이상 신호 4개, 영역별 탭 차트와 인사이트 문장.

- 값은 모두 data 모듈(Supabase metrics 테이블)에서 계산한다. 분석 해석으로 정한 기준은 아래 상수에만 둔다.
- 페이지(views/financials.py)는 이 모듈의 함수를 불러 배치만 한다.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core import data, model, ui

# ---- 분석 기준 (DB 값이 아닌 해석) ----
NPL_LINE = 8.0  # 고정이하여신비율 8% — 상호저축은행 감독규정 지점 설치 인가기준
LDR_LIMIT = 100.0  # 예대율 규제 한도
PRE_CRISIS = ("2021.03", "2023.12")  # 고정이하여신비율 '위기 전' 범위
LINK_SINCE = "2024.03"  # ROA · 연체율이 반대로 움직이기 시작한 구간
PHASES = ("부실 확대기", "재성장기")  # 그때(최신 분기와 같은 월, 2년 전) vs 지금(최신 분기)

ORANGE, TEAL, INDIGO, RED = "#EA580C", "#0F766E", "#4338CA", "#DC2626"
C_LIGHT = "#93C5FD"


def _s(metric: str, entity: str = data.COMPANY) -> pd.Series:
    return data.series(metric, entity)


def _qaxis(fig: go.Figure, qs: list[str], **kw) -> None:
    """분기 범주축 — 매년 3월과 마지막 분기만 'YY.MM' 으로 표시."""
    vals = [q for i, q in enumerate(qs) if (q.endswith(".03") and i < len(qs) - 2) or i == len(qs) - 1]
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=qs, tickvals=vals,
                     ticktext=[q[2:] for q in vals], **kw)  # fmt: skip


def _xi(q: str) -> int:
    """분기 → 범주축 위치. plotly.js 는 주석의 x='2024.06' 같은 문자열을 숫자로 읽으므로 위치(인덱스)로 넘긴다."""
    return data.quarters().index(q)


def _label(
    fig: go.Figure, x: str, y: float, text: str, color: str, ay: int = -18, xanchor: str = "center", **kw
) -> None:
    fig.add_annotation(x=_xi(x), y=y, text=f"<b>{text}</b>", showarrow=False, yshift=-ay,
                       xanchor=xanchor, font=dict(color=color, size=12), **kw)  # fmt: skip


def _vrect(fig: go.Figure, qs: list[str], q0: str, q1: str, color: str) -> None:
    fig.add_vrect(
        x0=qs.index(q0) - 0.5, x1=qs.index(q1) + 0.5, fillcolor=color, opacity=0.5, line_width=0, layer="below"
    )


# ============================================================================
# 1. 상단 — 현황 이상 신호 4개
# ============================================================================
@dataclass
class Signal:
    area: str
    title: str
    big: str
    sub: str
    fig: go.Figure
    pages: list[str]  # 다른 페이지로 가는 링크 (app.py 의 페이지 제목)


def _spark(
    lines: list[tuple[pd.Series, str, float]], lo: float, hi: float, ref: tuple[float, str] | None = None
) -> go.Figure:
    fig = go.Figure()
    for s, color, w in lines:
        fig.add_scatter(x=list(s.index), y=s.values, mode="lines", line=dict(color=color, width=w),
                        hovertemplate="%{x} %{y:.2f}%<extra></extra>")  # fmt: skip
        fig.add_scatter(x=[s.index[-1]], y=[s.iloc[-1]], mode="markers", marker=dict(color=color, size=7),
                        hoverinfo="skip")  # fmt: skip
    if ref:
        fig.add_hline(y=ref[0], line=dict(color=RED, dash="dash", width=1), annotation_text=ref[1],
                      annotation_font=dict(color="#B91C1C", size=10), annotation_position="bottom right")  # fmt: skip
    qs = list(lines[0][0].index)
    fig.update_layout(height=120, margin=dict(l=0, r=0, t=4, b=0), showlegend=False, plot_bgcolor="white",
                      paper_bgcolor="white", hovermode="x")  # fmt: skip
    fig.update_xaxes(type="category", showgrid=False, tickvals=[qs[0], qs[-1]], ticktext=[qs[0], qs[-1]],
                     tickfont=dict(size=10, color="#64748B"), linecolor="#E2E8F0")  # fmt: skip
    fig.update_yaxes(range=[lo, hi], visible=False)
    return fig


def signals() -> list[Signal]:
    qs = data.quarters()
    end = qs[-1]
    mon = end[-3:]
    # 수익성 — ROA 가 구조적이익률을 밑돈 구간
    roa, core = _s("ROA"), _s("구조적이익률")
    roa_from, n_roa = model.run_from(roa < core)
    s1 = Signal(
        "수익성", "ROA가 본업 이익률을 계속 밑돌고 있습니다", f"{roa[end] - core[end]:+.2f}%p",
        f"ROA {roa[end]:.2f}% − 구조적이익률 {core[end]:.2f}% · {roa_from}부터 {n_roa}분기 연속" if roa_from
        else f"ROA {roa[end]:.2f}% − 구조적이익률 {core[end]:.2f}%",
        _spark([(core, C_LIGHT, 2), (roa, ui.C_COMPANY, 2.5)], 0, max(core.max(), roa.max()) * 1.1),
        [],
    )  # fmt: skip
    # 유동성 — 같은 월끼리
    lq, lb = model.same_month(_s("유동성비율"), mon), model.same_month(_s("유동성비율", data.BENCH), mon)
    path = " → ".join(f"{v:.0f}%" for v in lq.iloc[-3:])
    m = f"{int(mon[1:])}월"
    s2 = Signal(
        "유동성", f"{m} 유동성비율이 기간 중 가장 낮습니다" if lq.iloc[-1] == lq.min() else f"{m} 유동성비율이 내려왔습니다",
        f"{lq.iloc[-1]:.0f}%", f"{m} 기준 {path} · 업계 {lb.iloc[-1]:.0f}%",
        _spark([(lb, ui.C_BENCH, 1.5), (lq, ui.C_COMPANY, 2.5)], 0, max(lq.max(), lb.max()) * 1.08, (100, "규제 100%")),
        [],
    )  # fmt: skip
    # 자산건전성 — 8% 초과 지속
    npl, nplb = _s("고정이하여신비율"), _s("고정이하여신비율", data.BENCH)
    npl_from, n_npl = model.run_from(npl > NPL_LINE)
    s3 = Signal(
        "자산건전성", f"부실 여신 비율이 {NPL_LINE:g}%를 넘은 채 이어집니다", f"{npl[end]:.2f}%",
        f"고정이하여신비율 · {npl_from}부터 {n_npl}분기 연속 {NPL_LINE:g}% 초과 · 업계 {nplb.iloc[-1]:.2f}%" if npl_from
        else f"고정이하여신비율 · 업계 {nplb.iloc[-1]:.2f}%",
        _spark([(nplb, ui.C_BENCH, 1.5), (npl, ui.C_COMPANY, 2.5)], 3, max(npl.max(), nplb.max()) + 1,
               (NPL_LINE, f"{NPL_LINE:g}%")),
        [],
    )  # fmt: skip
    # 자본적정성 — 업계 격차
    bis, bisb = _s("BIS비율"), _s("BIS비율", data.BENCH)
    _, _, gnow = data.bench_gap("BIS비율")
    dec = model.longest_decline(bis)
    cap_sub = (
        f"BIS 비율 {dec['v0']:.2f}% → {dec['v1']:.2f}% · {dec['q0']}~{dec['q1']} 연속 하락"
        if dec
        else f"BIS 비율 {bis[end]:.2f}%"
    )
    s4 = Signal(
        "자본적정성", "BIS 비율은 업계보다 높지만 격차가 줄었습니다", f"{gnow:.1f}%p",
        cap_sub,
        _spark([(bisb, ui.C_BENCH, 1.5), (bis, ui.C_COMPANY, 2.5)], bisb.min() - 2, bis.max() + 2),
        ["원인 분석", "위기상황분석"],
    )  # fmt: skip
    return [s1, s2, s3, s4]


# ============================================================================
# 2. 영역별 탭 — 차트(go.Figure)와 인사이트 문장을 함께 돌려준다
# ============================================================================
def _base(fig: go.Figure, height: int, qs: list[str], suffix: str = "%") -> go.Figure:
    ui.layout(fig, height, legend=False)
    fig.update_layout(margin=dict(l=10, r=10, t=14, b=10))
    fig.update_yaxes(ticksuffix=suffix)
    _qaxis(fig, qs)
    return fig


# ---- 수익성 ----
def roa_band() -> tuple[go.Figure, str]:
    roa, core = _s("ROA"), _s("구조적이익률")
    qs = list(roa.index)
    fig = go.Figure()
    for i in range(len(qs) - 1):
        below = (roa.iloc[i] + roa.iloc[i + 1]) / 2 < (core.iloc[i] + core.iloc[i + 1]) / 2
        fig.add_scatter(x=[qs[i], qs[i + 1], qs[i + 1], qs[i]],
                        y=[roa.iloc[i], roa.iloc[i + 1], core.iloc[i + 1], core.iloc[i]],
                        fill="toself", mode="none", fillcolor="rgba(252,165,165,.55)" if below else "rgba(153,246,228,.55)",
                        hoverinfo="skip", showlegend=False)  # fmt: skip
    fig.add_scatter(x=qs, y=core.values, name="구조적이익률", mode="lines", line=dict(color=C_LIGHT, width=2),
                    hovertemplate="%{y:.2f}%")  # fmt: skip
    fig.add_scatter(x=qs, y=roa.values, name="ROA", mode="lines+markers", line=dict(color=ui.C_COMPANY, width=2.5),
                    marker=dict(size=6), hovertemplate="%{y:.2f}%")  # fmt: skip
    gap = core - roa
    worst = gap.idxmax()
    fig.add_annotation(x=_xi(worst), y=(roa[worst] + core[worst]) / 2, text="<b>대손비용 등 부담</b>", showarrow=False,
                       font=dict(color="#991B1B", size=12))  # fmt: skip
    end = qs[-1]
    _label(fig, end, core[end], f"구조적이익률 {core[end]:.2f}%", "#3B82F6", ay=-14, xanchor="right")
    _label(fig, end, roa[end], f"ROA {roa[end]:.2f}%", ui.C_COMPANY, ay=16, xanchor="right")
    fig.update_yaxes(rangemode="tozero")
    since, n = model.run_from(roa < core)
    if since:
        text = (f"<b>{since[:4]}년 {int(since[5:])}월부터 {n}분기 연속</b> ROA가 구조적이익률보다 낮게 나타나고 있습니다. "
                f"현재 ROA는 {roa[end]:.2f}%, 구조적이익률은 {core[end]:.2f}%로, 본업에서 창출한 이익이 "
                "대손비용 등의 부실 관련 부담으로 인해 감소하고 있습니다.")  # fmt: skip
    else:  # 최신 분기에 ROA 가 구조적이익률 이상이면
        text = f"현재 ROA는 {roa[end]:.2f}%, 구조적이익률은 {core[end]:.2f}%로, ROA가 구조적이익률보다 높습니다."
    return _base(fig, 340, qs), text


def nim() -> tuple[go.Figure, str]:
    s = _s("NIM")
    qs = list(s.index)
    fig = go.Figure()
    fig.add_scatter(x=qs, y=s.values, mode="lines+markers", line=dict(color=TEAL, width=2.5), marker=dict(size=6),
                    hovertemplate="%{y:.2f}%", name="NIM")  # fmt: skip
    lo = s.idxmin()
    _label(fig, lo, s[lo], f"{s[lo]:.2f}%", TEAL, ay=18)
    _label(fig, qs[-1], s.iloc[-1], f"{s.iloc[-1]:.2f}%", TEAL, ay=-16, xanchor="right")
    text = (f"NIM은 <b>{s[lo]:.2f}%({lo}) → {s.iloc[-1]:.2f}%</b>로 올랐습니다. 이자 마진은 좋아졌지만 ROA는 내려가, "
            "마진이 최종 이익으로 이어지지 않고 있습니다.")  # fmt: skip
    return _base(fig, 340, qs), text


def profit_breakdown() -> tuple[str, str, str]:
    """이익 체력 분해 — (카드 제목, 막대 HTML, 인사이트). 값은 위기상황분석 출발점(stress_base step 0)."""
    b = model.profit_breakdown()
    refund = b["credit"] < 0
    steps = [
        ("이자마진 + 비이자손익", 0.0, b["core"], f"{b['core']:+.2f}", "core", False),
        ("판관비", b["core"], b["pre"], f"{-b['sga']:+.2f}", "sga", False),
        ("대손 전 이익", 0.0, b["pre"], f"{b['pre']:.2f}", "pre", True),
        ("대손충당금 환입" if refund else "대손비용", b["pre"], b["roa"], f"{-b['credit']:+.2f}",
         "refund" if refund else "credit", False),
        ("세전 ROA", 0.0, b["roa"], f"{b['roa']:.2f}", "roa", True),
    ]  # fmt: skip
    title = f"이익 체력 분해 — {b['quarter']}"
    if refund:
        text = (f"대손 전 이익 <b>{b['pre']:.2f}%</b>에 대손충당금 환입 {-b['credit']:.2f}%가 더해져 "
                f"세전 ROA는 {b['roa']:.2f}%입니다.")  # fmt: skip
    else:
        share = b["credit"] / b["pre"] * 100 if b["pre"] > 0 else float("nan")
        text = (f"대손 전 이익 <b>{b['pre']:.2f}%</b> 중 대손비용 {b['credit']:.2f}%가 <b>{share:.0f}%를 가져가</b>, "
                f"남는 세전 ROA는 {b['roa']:.2f}%입니다.")  # fmt: skip
        if share >= 50:
            text += " 버는 힘보다 부실 비용이 이익을 좌우하고 있습니다."
    return title, ui.step_bars(steps), text


# ---- 유동성 ----
def liquidity_heatmap() -> tuple[go.Figure, str]:
    s, b = _s("유동성비율"), _s("유동성비율", data.BENCH)
    end = s.index[-1]
    mon = end[-3:]
    years = sorted({q[:4] for q in s.index})
    months = ["03", "06", "09", "12"]
    z = [[s.get(f"{y}.{m}", np.nan) for m in months] for y in years]
    text = [[f"{v:.0f}%" if not np.isnan(v) else "–" for v in row] for row in z]
    fig = go.Figure(go.Heatmap(z=z, x=[f"{int(m)}월" for m in months], y=years, text=text, texttemplate="%{text}",
                               textfont=dict(size=13), colorscale="Blues", showscale=False, xgap=4, ygap=4,
                               hovertemplate="%{y}년 %{x} · %{text}<extra></extra>"))  # fmt: skip
    yi, mi = years.index(end[:4]), months.index(end[-2:])
    fig.add_shape(type="rect", x0=mi - 0.5, x1=mi + 0.5, y0=yi - 0.5, y1=yi + 0.5, line=dict(color=ORANGE, width=3))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white", paper_bgcolor="white",
                      font=ui.FONT)  # fmt: skip
    fig.update_xaxes(side="top", showgrid=False)
    fig.update_yaxes(autorange="reversed", type="category", showgrid=False)
    js = model.same_month(s, mon)
    m = f"{int(mon[1:])}월"
    path = " → ".join(f"{v:.0f}%" for v in js.iloc[-3:])
    low = f"{path}로 <b>기간 최저</b>이고" if js.iloc[-1] == js.min() else f"{path}이고"
    text = (f"계절성이 있어 같은 분기끼리 비교했을 때, {m} 기준 {low}, "
            f"같은 시점 업계 평균({b.get(end, np.nan):.0f}%)보다 {'낮습니다' if s[end] < b.get(end, np.inf) else '높습니다'}.")  # fmt: skip
    return fig, text


def ldr() -> tuple[go.Figure, str]:
    s = _s("예대율")
    qs = list(s.index)
    fig = go.Figure()
    fig.add_hline(y=LDR_LIMIT, line=dict(color=RED, dash="dash", width=1.2), annotation_text=f"규제 한도 {LDR_LIMIT:g}%",
                  annotation_font=dict(color="#B91C1C", size=11), annotation_position="top right")  # fmt: skip
    fig.add_scatter(x=qs, y=s.values, mode="lines+markers", line=dict(color=ui.C_COMPANY, width=2.5),
                    marker=dict(size=6), hovertemplate="%{y:.1f}%", name="예대율")  # fmt: skip
    hi = s.idxmax()
    _label(fig, hi, s[hi], f"{s[hi]:.1f}%", ui.C_COMPANY, ay=-14)
    _label(fig, qs[-1], s.iloc[-1], f"{s.iloc[-1]:.1f}%", ui.C_COMPANY, ay=16, xanchor="right")
    early = s.loc[:"2022.12"]
    text = (
        f"2021~2022년엔 {early.mean():.0f}% 안팎으로 한도에 가까웠지만 지금은 <b>{s.iloc[-1]:.1f}%</b>로 내려왔습니다."
    )
    return _base(fig, 340, qs), text


# ---- 자산건전성 ----
def npl_gap() -> tuple[go.Figure, str]:
    gap = (_s("고정이하여신비율") - _s("고정이하여신비율", data.BENCH)).dropna()
    qs = list(gap.index)
    fig = go.Figure()
    fig.add_bar(x=qs, y=gap.values, marker_color=[ui.C_COMPANY if v <= 0 else ORANGE for v in gap.values],
                hovertemplate="%{y:+.2f}%p<extra></extra>")  # fmt: skip
    for q0, q1 in data.SHADES.values():
        if q0 in qs and q1 in qs:
            _vrect(fig, qs, q0, q1, "#FDE68A")
    fig.add_hline(y=0, line=dict(color="#334155", width=1))
    _label(fig, qs[-1], gap.iloc[-1], f"{gap.iloc[-1]:+.2f}%p", ORANGE if gap.iloc[-1] > 0 else ui.C_COMPANY,
           ay=-14 if gap.iloc[-1] > 0 else 14)  # fmt: skip
    lim = float(np.ceil(gap.abs().max()))
    fig.update_yaxes(range=[-lim, lim])
    _base(fig, 320, qs, "%p")
    fig.update_layout(bargap=0.38)
    runs = (gap >= 0).cumsum()[gap < 0]  # 업계보다 낮았던 연속 구간 중 가장 긴 것
    neg = runs[runs == runs.value_counts().idxmax()] if len(runs) else runs
    back_from, _ = model.run_from(gap > 0)
    text = f"{neg.index[0]}~{neg.index[-1]}엔 업계보다 낮았지만 " if len(neg) else ""
    text += (
        f"<b>{back_from}부터 다시 높아졌습니다</b> (현재 {gap.iloc[-1]:+.2f}%p). "
        if back_from
        else f"현재 {gap.iloc[-1]:+.2f}%p. "
    )
    if data.SHADES:
        text += "2025년의 하락은 실질 개선보다 매각·상각 영향이 큽니다."
    return fig, text


def loss_risk() -> tuple[go.Figure, str]:
    s, b = _s("손실위험도가중여신비율"), _s("손실위험도가중여신비율", data.BENCH)
    qs = list(s.index)
    fig = go.Figure()
    fig.add_scatter(x=list(b.index), y=b.values, mode="lines", line=dict(color=ui.C_BENCH, width=2, dash="dot"),
                    name=data.BENCH_LABEL, hovertemplate="%{y:.1f}%")  # fmt: skip
    fig.add_scatter(x=qs, y=s.values, mode="lines+markers", line=dict(color=ui.C_COMPANY, width=2.5),
                    marker=dict(size=6), name=data.COMPANY, hovertemplate="%{y:.1f}%")  # fmt: skip
    _label(fig, qs[-1], s.iloc[-1], f"푸른 {s.iloc[-1]:.1f}%", ui.C_COMPANY, ay=16, xanchor="right")
    _label(fig, b.index[-1], b.iloc[-1], f"업계 {b.iloc[-1]:.1f}%", "#64748B", ay=-14, xanchor="right")
    if s.iloc[-1] < b.iloc[-1]:
        text = (f"현재 <b>{s.iloc[-1]:.1f}%로 업계({b.iloc[-1]:.1f}%)보다 낮으며</b>, 부실 여신은 늘었지만 "
                "손실 가중 기준으로는 양호합니다.")  # fmt: skip
    else:
        text = f"현재 <b>{s.iloc[-1]:.1f}%로 업계({b.iloc[-1]:.1f}%)보다 높습니다</b>."
    return _base(fig, 320, qs), text


def _mix_chart(metric: str) -> tuple[go.Figure, pd.Series, pd.Series]:
    """대출 구성 비중 추이 — 진한 선 = 푸른저축은행, 회색 선 = 업계 평균 (끝 값 표시)."""
    s, b = _s(metric), _s(metric, data.BENCH)
    qs = list(s.index)
    fig = go.Figure()
    fig.add_scatter(x=list(b.index), y=b.values, mode="lines", line=dict(color=ui.C_BENCH, width=2),
                    name=data.BENCH_LABEL, hovertemplate="%{y:.1f}%")  # fmt: skip
    fig.add_scatter(x=qs, y=s.values, mode="lines+markers", line=dict(color=ui.C_COMPANY, width=2.5),
                    marker=dict(size=5), name=data.COMPANY, hovertemplate="%{y:.1f}%")  # fmt: skip
    _label(fig, qs[-1], s.iloc[-1], f"푸른 {s.iloc[-1]:.1f}%", ui.C_COMPANY, ay=-14, xanchor="right")
    _label(fig, b.index[-1], b.iloc[-1], f"업계 {b.iloc[-1]:.1f}%", "#64748B", ay=-14, xanchor="right")
    lo, hi = min(s.min(), b.min()), max(s.max(), b.max())
    pad = (hi - lo) * 0.15 + 1
    fig = _base(fig, 300, qs)
    fig.update_yaxes(range=[lo - pad, hi + pad])
    return fig, s, b


def re_loan_share() -> tuple[go.Figure, str]:
    """부동산담보대출 비중 — 푸른의 최저 분기 이후 변화와 업계 변화, 현재 격차."""
    fig, s, b = _mix_chart("부동산담보대출 비중")
    end, lo = s.index[-1], s.idxmin()
    gap, ratio = s[end] - b[end], s[end] / b[end]
    trend = "줄었습니다" if b[end] < b.get(lo, b.iloc[0]) else "늘었습니다"
    if lo != end:
        text = (f"푸른저축은행의 부동산담보대출 비중은 <b>{lo} {s[lo]:.1f}% 이후 늘어 {end} {s[end]:.1f}%</b>가 됐고, "
                f"같은 기간 업계 평균은 {b[lo]:.1f}% → {b[end]:.1f}%로 {trend}. ")  # fmt: skip
    else:
        text = f"푸른저축은행의 부동산담보대출 비중은 {end} {s[end]:.1f}%로 기간 중 가장 낮습니다. "
    text += (f"지금은 <b>업계의 {ratio:.1f}배 수준</b>입니다 (격차 {gap:.1f}%p)." if gap > 0
             else f"업계({b[end]:.1f}%)보다 {abs(gap):.1f}%p 낮습니다.")  # fmt: skip
    return fig, text


def secured_share() -> tuple[go.Figure, str]:
    """담보·보증대출 비중 — 업계를 계속 웃돌기 시작한 분기와 현재 격차."""
    fig, s, b = _mix_chart("담보·보증대출 비중")
    gap = (s - b).dropna()
    end = gap.index[-1]
    since, n = model.run_from(gap > 0)
    if since and since != gap.index[0]:
        before = gap.index[gap.index.get_loc(since) - 1]
        text = (f"{before}까지는 업계와 비슷하거나 낮았지만, <b>{since}부터 업계를 웃돌며 격차가 벌어져</b> "
                f"지금은 {s[end]:.1f}%로 업계({b[end]:.1f}%)보다 <b>{gap[end]:.1f}%p 높습니다.</b>")  # fmt: skip
    elif since:
        text = (
            f"기간 내내 업계보다 높고, 지금은 {s[end]:.1f}%로 업계({b[end]:.1f}%)보다 <b>{gap[end]:.1f}%p 높습니다.</b>"
        )
    else:
        text = f"지금은 {s[end]:.1f}%로 업계({b[end]:.1f}%)보다 {abs(gap[end]):.1f}%p 낮습니다."
    return fig, text


# ---- 자본적정성 ----
def bis() -> tuple[go.Figure, str]:
    s, b = _s("BIS비율"), _s("BIS비율", data.BENCH)
    qs = list(s.index)
    dec = model.longest_decline(s)
    fig = go.Figure()
    fig.add_scatter(x=list(b.index), y=b.values, mode="lines", line=dict(color=ui.C_BENCH, width=2, dash="dot"),
                    name=data.BENCH_LABEL, hovertemplate="%{y:.1f}%")  # fmt: skip
    fig.add_scatter(x=qs, y=s.values, mode="lines+markers", line=dict(color=C_LIGHT, width=2.5),
                    marker=dict(size=6, color=C_LIGHT), name=data.COMPANY, hovertemplate="%{y:.2f}%")  # fmt: skip
    if dec:
        seg = s.loc[dec["q0"] : dec["q1"]]
        fig.add_scatter(x=list(seg.index), y=seg.values, mode="lines", line=dict(color=ui.C_COMPANY, width=4.5),
                        hoverinfo="skip", name="연속 하락")  # fmt: skip
    _label(fig, qs[-1], s.iloc[-1], f"푸른 {s.iloc[-1]:.2f}%", ui.C_COMPANY, ay=-16, xanchor="right")
    _label(fig, b.index[-1], b.iloc[-1], f"업계 {b.iloc[-1]:.1f}%", "#64748B", ay=16, xanchor="right")
    lo = np.floor(min(s.min(), b.min()) / 5) * 5 - 1
    fig.update_yaxes(range=[lo, np.ceil(max(s.max(), b.max()) / 5) * 5])
    text = ""
    if dec:
        text = (f"<b>{dec['q0']}~{dec['q1']} {dec['n']}분기 연속 하락</b>({dec['v0']:.2f}% → {dec['v1']:.2f}%)"
                + (f"한 뒤 {qs[-1]} {s.iloc[-1]:.2f}%로 {'조금 올랐습니다' if s.iloc[-1] > dec['v1'] else '이어지고 있습니다'}. "
                   if dec["q1"] != qs[-1] else "했습니다. "))  # fmt: skip
    text += f"업계 평균({b.iloc[-1]:.1f}%)과의 격차는 줄었습니다."
    return _base(fig, 380, qs), text


# ---- 영역 간 연결 ① 부실 확대기 vs 재성장기 ----
def compare_points() -> tuple[str, str]:
    """비교 시점 — (그때, 지금) = (최신 분기와 같은 월의 2년 전, 최신 분기)."""
    end = data.latest()
    return f"{int(end[:4]) - 2}{end[4:]}", end


def compare() -> tuple[go.Figure, str]:
    t0, t1 = compare_points()
    mon = t1[-3:]
    lqj = model.same_month(_s("유동성비율"), mon)
    npl = _s("고정이하여신비율")
    pre = npl.loc[PRE_CRISIS[0] : PRE_CRISIS[1]]
    bis_, ast = _s("BIS비율"), _s("자산총계") / 1e6
    rows = [  # (영역, 지표, 범위 시리즈, 형식, 색)
        ("건전성", "고정이하여신비율", npl, "{:.2f}%", "#64748B"),
        ("유동성", f"유동성비율 ({int(mon[1:])}월)", lqj, "{:.0f}%", RED),
        ("자본적정성", "BIS 비율", bis_, "{:.2f}%", RED),
        ("성장", "자산총계", ast, "{:.2f}조", INDIGO),
    ]
    c0, c1 = ORANGE, ui.C_COMPANY
    fig = go.Figure()
    ys = list(range(len(rows)))[::-1]
    for (_area, name, s, fmt, col), y in zip(rows, ys, strict=True):
        lo, hi = s.min(), s.max()
        pos = lambda v, lo=lo, hi=hi: (v - lo) / (hi - lo)  # noqa: E731
        a, b = s[t0], s[t1]
        fig.add_shape(type="line", x0=0, x1=1, y0=y, y1=y, line=dict(color="#E2E8F0", width=12), layer="below")
        if name == "고정이하여신비율":
            fig.add_shape(type="line", x0=pos(pre.min()), x1=pos(pre.max()), y0=y, y1=y, line=dict(color="#A7F3D0", width=12),
                          layer="below")  # fmt: skip
            fig.add_annotation(x=(pos(pre.min()) + pos(pre.max())) / 2, y=y, yshift=-20, text="위기 전 범위", showarrow=False,
                               font=dict(size=11, color="#047857"))  # fmt: skip
            tag = "거의 그대로" if abs(b - a) < 1 else f"{b - a:+.2f}%p"
        else:
            fig.add_annotation(x=0, y=y, yshift=-20, xanchor="left", showarrow=False, font=dict(size=11, color="#94A3B8"),
                               text=f"최저 {fmt.format(lo)}" + (f" ({s.idxmin()[2:]})" if name == "BIS 비율" else ""))  # fmt: skip
            tag = (
                f"{(b / a - 1) * 100:+.0f}%"
                if "조" in fmt
                else (f"{b - a:+.0f}%p" if "0f" in fmt else f"{b - a:+.2f}%p")
            )
        fig.add_annotation(x=1, y=y, yshift=-20, xanchor="right", showarrow=False, font=dict(size=11, color="#94A3B8"),
                           text=f"최고 {fmt.format(hi)}")  # fmt: skip
        if abs(pos(b) - pos(a)) > 0.04:
            fig.add_annotation(x=pos(b), y=y, ax=pos(a), ay=y, xref="x", yref="y", axref="x", ayref="y", showarrow=True,
                               arrowhead=2, arrowsize=1.2, arrowwidth=2.5, arrowcolor=col, standoff=8, startstandoff=8,
                               text="")  # fmt: skip
        near = abs(pos(b) - pos(a)) < 0.15
        for v, c, q, side in [(a, c0, t0, 1 if pos(a) > pos(b) else -1), (b, c1, t1, 1 if pos(b) >= pos(a) else -1)]:
            fig.add_scatter(x=[pos(v)], y=[y], mode="markers", marker=dict(size=15, color=c, line=dict(color="white", width=2)),
                            hovertemplate=f"{name} · {q}: {fmt.format(v)}<extra></extra>", showlegend=False)  # fmt: skip
            fig.add_annotation(x=pos(v), y=y, yshift=18, showarrow=False, text=f"<b>{fmt.format(v)}</b>",
                               xanchor=("left" if side > 0 else "right") if near else "center",
                               font=dict(size=12.5, color=c))  # fmt: skip
        fig.add_annotation(x=1.2, y=y, showarrow=False, text=f"<b>{tag}</b>", font=dict(size=12.5, color=col),
                           bgcolor="rgba(148,163,184,.12)" if col == "#64748B" else ("rgba(220,38,38,.1)" if col == RED
                                                                                       else "rgba(67,56,202,.1)"),
                           borderpad=6)  # fmt: skip
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white", paper_bgcolor="white",
                      showlegend=False, font=ui.FONT,
                      hovermode="closest")  # fmt: skip
    fig.update_xaxes(range=[-0.03, 1.32], visible=False, fixedrange=True)
    fig.update_yaxes(range=[-0.6, len(rows) - 0.4], tickvals=ys, fixedrange=True, showgrid=False, zeroline=False,
                     ticktext=[f"<span style='color:#64748B;font-size:11px'>{r[0]}</span><br><b>{r[1]}</b>" for r in rows])  # fmt: skip
    text = (f"<b>부실 수준은 2년 전과 비슷한데, 버틸 힘은 크게 줄었습니다.</b> 고정이하여신비율은 {npl[t0]:.2f}% → "
            f"{npl[t1]:.2f}%로 거의 그대로이고, 위기 전으로 돌아가지 못했습니다. "
            f"같은 기간 {int(mon[1:])}월 유동성비율은 {lqj[t0]:.0f}% → {lqj[t1]:.0f}%"
            + (f"로 {int(mon[1:])}월 기준 기간 최저" if lqj[t1] == lqj.min() else "")
            + f", BIS 비율은 {bis_[t0]:.2f}% → {bis_[t1]:.2f}%로 내려왔고"
            + f", 자산총계는 {ast[t0]:.2f}조 → {ast[t1]:.2f}조로 늘었습니다. "
            "<b>다음에 부실이 발생할 경우 버틸 여력이 예전보다 줄어든 상태입니다.</b>")  # fmt: skip
    return fig, text


def compare_legend() -> str:
    t0, t1 = compare_points()
    dot = '<span style="display:inline-block;width:11px;height:11px;border-radius:50%;background:{};vertical-align:-1px"></span>'
    return (
        f'<div class="legend-row">{dot.format(ORANGE)} {PHASES[0]} · {t0}'
        f'<span style="margin-left:18px"></span>{dot.format(ui.C_COMPANY)} {PHASES[1]} · {t1}'
        '<span style="margin-left:18px"></span><span style="display:inline-block;width:22px;height:8px;'
        f'border-radius:4px;background:#E2E8F0"></span> {data.quarters()[0][:4]}~{t1[:4]} 기간 범위</div>'
    )


# ---- 영역 간 연결 ② 연체율 vs ROA ----
def roa_delinquency() -> tuple[go.Figure, str]:
    roa, core, dl = _s("ROA"), _s("구조적이익률"), _s("연체율")
    qs = list(roa.index)
    peak, end = dl.idxmax(), qs[-1]
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12, subplot_titles=("<b>ROA</b>", "<b>연체율</b>")
    )
    for r in (1, 2):
        fig.add_vrect(x0=qs.index(LINK_SINCE) - 0.5, x1=len(qs) - 0.5, fillcolor="#F1F5F9", opacity=1, line_width=0,
                      layer="below", row=r, col=1)  # fmt: skip
        for q in (peak, end):
            fig.add_vline(x=qs.index(q), line=dict(color="#94A3B8", dash="dot", width=1), row=r, col=1)
    big = [9 if q in (peak, end) else 5 for q in qs]
    fig.add_scatter(x=qs, y=core.values, mode="lines", line=dict(color="#CBD5E1", width=1.8, dash="dash"),
                    name="구조적이익률", hovertemplate="%{y:.2f}%", row=1, col=1)  # fmt: skip
    fig.add_scatter(x=qs, y=roa.values, mode="lines+markers", line=dict(color=ui.C_COMPANY, width=2.5),
                    marker=dict(size=big), name="ROA", hovertemplate="%{y:.2f}%", row=1, col=1)  # fmt: skip
    fig.add_scatter(x=qs, y=dl.values, mode="lines+markers", line=dict(color=ORANGE, width=2.5),
                    marker=dict(size=big), name="연체율", hovertemplate="%{y:.2f}%", row=2, col=1)  # fmt: skip
    prev = qs[-2]
    for q, txt, color, row, y, shift in [
        (peak, f"{roa[peak]:.2f}%", "#1D4ED8", 1, roa[peak], -18),
        (end, f"{roa[prev]:.2f}→{roa[end]:.2f}%", "#1D4ED8", 1, roa[end], -18),
        (peak, f"{dl[peak]:.2f}%", "#9A3412", 2, dl[peak], 16),
        (end, f"{dl[prev]:.2f}→{dl[end]:.2f}%", "#9A3412", 2, dl[end], 16),
    ]:
        fig.add_annotation(x=_xi(q), y=y, yshift=shift, text=f"<b>{txt}</b>", showarrow=False, row=row, col=1,
                           xanchor="center" if q == peak else "right", font=dict(size=12, color=color))  # fmt: skip
    fig.add_annotation(x=_xi(LINK_SINCE) - 0.5, y=1.06, yref="paper", xanchor="left", showarrow=False,
                       text="<b>2024년 이후 · 반대로 움직인 구간</b>", font=dict(size=11, color="#475569"))  # fmt: skip
    ui.layout(fig, 420, legend=False)
    fig.update_layout(margin=dict(l=10, r=10, t=34, b=10))
    fig.update_yaxes(ticksuffix="%")
    fig.update_yaxes(rangemode="tozero", row=1, col=1)
    for a in fig.layout.annotations[:2]:  # 소제목 왼쪽 정렬
        a.update(x=0, xanchor="left", font=dict(size=13, color="#1E293B"))
    _qaxis(fig, qs)
    same_q = "가 " + peak + " 같은 분기입니다" if roa.idxmin() == peak else f"는 각각 {roa.idxmin()} · {peak}입니다"
    text = (f"<b>ROA 최저와 연체율 최고{same_q}.</b> {LINK_SINCE[:4]}년 이후 ROA는 연체율과 반대로 움직였고"
            + (f", {end}에도 연체율이 오르자 ROA가 꺾였습니다. " if dl[end] > dl[prev] and roa[end] < roa[prev] else ". ")
            + "본업 이익(구조적이익률)은 비슷한데 ROA만 내려가, <b>수익성에서 빠져나가는 돈은 부실 관련 비용으로 판단됩니다.</b>")  # fmt: skip
    return fig, text
