"""통합 페이지 재료 — 기업 소개, KPI 5개, 분석 결과 3영역(위기상황분석 · 원인 분석 · 전략)과 결론 문장.

값은 data · model 에서 계산한다. 페이지(views/overview.py)는 이 모듈의 함수를 불러 배치만 한다.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from core import data, model, ui

# ---- 기업 소개 (DB 값이 아닌 고정 문구) ----
INTRO_TAGS = ["1971년 설립", "서울 소재", "국내 저축은행 중 유일한 상장사"]
INTRO_TEXT = (
    "상호저축은행법에 따라 저축은행 업무를 영위하며, 고객의 예수금을 통해 조달한 자금을"
    "<br>대출, 금융기관 예치 및 유가증권 투자 등을 통해 운용하는 기업."
)
KIS_LINE = "업계 대비 우수한 자본적정성이 열위한 자산건전성을 상당 부분 보완한다고 평가"

# ---- 대표 전략 (전략 시뮬레이터 프리셋 이름) ----
STRATEGIES = ["최고 수준 회복", "중기 자본확충 병행"]
STRATEGY_COLOR = {"현상 유지": "#94A3B8", "최고 수준 회복": "#2563EB", "중기 자본확충 병행": "#0F766E"}
SCENARIO_COLOR = {"레고랜드 사태": "#DC2626", "저축은행 사태": "#D97706"}
ORANGE = "#EA580C"

# KPI — (표시명, 지표, 비교: 'yoy' 전년 동기 · 'qoq' 전분기)
KPIS = [
    ("당기순이익", "당기순이익", "yoy"),
    ("ROA", "ROA", "qoq"),
    ("유동성비율", "유동성비율", "yoy"),  # 계절성이 커서 같은 분기끼리 비교
    ("고정이하여신비율", "고정이하여신비율", "qoq"),
    ("BIS 비율", "BIS비율", "qoq"),
]


def kpis() -> list[dict]:
    """KPI 카드 값 — label, value(표시 문자열), delta(표시 문자열), delta_color."""
    end = data.latest()
    out = []
    for label, metric, how in KPIS:
        pq = data.prev_quarter(end, 4 if how == "yoy" else 1)
        txt = "전년 동기 대비" if how == "yoy" else "전분기 대비"
        v, pv = data.value(metric, end), data.value(metric, pq)
        meta = data.METRICS[metric]
        if meta["unit"] == "백만원":
            shown, delta = ui.eok(v), f"{ui.eok(v - pv, sign=True)} {txt}"
        else:
            shown, delta = ui.pct(v), f"{v - pv:+.2f}%p {txt}"
        out.append(dict(label=label, value=shown, delta=delta, color="normal" if meta["better"] > 0 else "inverse"))
    return out


def _path_chart(lines: list[tuple[str, pd.DataFrame, str, str | None]], height: int) -> go.Figure:
    """위기 시 BIS 비율 경로 — (이름, stress_path 결과, 색, 점선) 목록. 끝 값은 선 오른쪽에 표시."""
    fig = go.Figure()
    for name, p, color, dash in lines:
        last = [""] * (len(p) - 1) + [f"<b>{p.bis.iloc[-1]:.2f}%</b>"]
        fig.add_scatter(x=list(p.quarter), y=p.bis, name=name, mode="lines+markers+text", text=last,
                        textposition="middle right", textfont=dict(color=color, size=12),
                        line=dict(color=color, width=2 if dash else 2.5, dash=dash), marker=dict(size=5), cliponaxis=False,
                        hovertemplate="%{y:.2f}%")  # fmt: skip
    ui.layout(fig, height)
    qs = list(lines[0][1].quarter)
    fig.update_xaxes(type="category", tickvals=qs[::2], range=[-0.3, len(qs) + 0.3])
    fig.update_yaxes(ticksuffix="%")
    fig.update_layout(margin=dict(l=10, r=10, t=10, b=10))
    return fig


# ---- 위기상황분석 ----
def stress() -> tuple[list[dict], go.Figure, str]:
    cards, lines = [], []
    for sc in data.SCENARIOS:
        r = model.stress_summary(sc)
        cards.append(dict(name=sc, low=r["low"], drop=r["drop"], low_q=r["low_q"], color=SCENARIO_COLOR[sc]))
        lines.append((sc, model.stress_path(sc), SCENARIO_COLOR[sc], None))
    first = model.stress_summary(data.SCENARIOS[0])
    text = (f"{data.SCENARIOS[0]} 수준의 충격이 오면 BIS 비율은 {first['start']:.2f}%에서 3년 뒤 <b>{first['low']:.2f}%</b>까지 "
            "내려갑니다. 두 시나리오 모두 3년 내내 하락이 이어집니다.")  # fmt: skip
    return cards, _path_chart(lines, 230), text


# ---- 원인 분석 ----
def _cum() -> tuple[pd.Series, pd.Series]:
    w = data.contrib_wide()
    cum = w[w.period_type == "누적"].set_index("entity")
    return cum.loc[data.COMPANY], cum.loc[data.BENCH]


def cause() -> tuple[dict, go.Figure, str]:
    p, b = _cum()
    label = data.contrib_labels()
    top = sorted(data.CONTRIB_VARS, key=lambda c: -abs(p[c]))[:4]
    names, vals = [label[c] for c in top], [float(p[c]) for c in top]
    fig = go.Figure(go.Bar(x=vals, y=names, orientation="h", marker_color=[ORANGE if v < 0 else ui.C_COMPANY for v in vals],
                           text=[f"<b>{v:+.2f}%p</b>" for v in vals], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x:+.2f}%p<extra></extra>"))  # fmt: skip
    ui.layout(fig, 230, legend=False)
    lim = max(abs(v) for v in vals) * 1.45
    fig.update_xaxes(range=[-lim, lim], ticksuffix="%p", zeroline=True, zerolinecolor="#334155", zerolinewidth=1.5)
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(margin=dict(l=10, r=10, t=10, b=10), hovermode="closest")
    head = dict(dbis=float(p.dbis), t0=float(p.bis_t0), t1=float(p.bis_t1), q0=p.period_start, q1=p.period_end,
                bench=float(b.dbis))  # fmt: skip
    text = (f"가장 크게 낮춘 항목은 <b>{names[0]}({vals[0]:+.2f}%p)</b>입니다. 이익잉여금({p.cap_retained:+.2f}%p)이 받쳤지만 "
            f"위험가중자산 증가({p.total_rwa:+.2f}%p)를 다 메우지 못했습니다. 같은 기간 업계 BIS 비율은 {b.dbis:+.2f}%p로 "
            f"{'올랐습니다' if b.dbis > 0 else '내려갔습니다'}.")  # fmt: skip
    return head, fig, text


# ---- 전략 ----
def strategy() -> tuple[dict, list[dict], go.Figure, str]:
    pre = model.presets()
    sc = data.SCENARIOS[0]
    base_ = dict(normal=model.normal_bis(pre["현상 유지"])["bis"], low=model.stress_summary(sc)["low"], scenario=sc)
    rows, lines = [], [("현상 유지", model.stress_path(sc), STRATEGY_COLOR["현상 유지"], "dot")]
    for name in STRATEGIES:
        s = pre[name]
        how = f"RWA {s.rwa_cut / ui.E:,.0f}억 감축 · 배당 {s.dividend / ui.E:.1f}억" + (
            f" · {s.years}년 유보" if s.years else ""
        )
        rows.append(dict(name=name, solution=s.group.split(" · ")[0], how=how, color=STRATEGY_COLOR[name],
                         normal=model.normal_bis(s)["bis"], low=model.stress_summary(sc, s)["low"]))  # fmt: skip
        lines.append((name, model.stress_path(sc, s), STRATEGY_COLOR[name], None))
    r1, r2 = rows
    text = (f"{sc} 수준의 위기가 와도 <b>{r1['name']}</b>은 BIS 비율을 지금({base_['normal']:.2f}%)과 비슷한 {r1['low']:.2f}%로 "
            f"지키고, <b>{r2['name']}</b>은 현상 유지보다 {r2['low'] - base_['low']:+.2f}%p 높은 {r2['low']:.2f}%를 지킵니다.")  # fmt: skip
    return base_, rows, _path_chart(lines, 200), text


def conclusion(base_: dict, rows: list[dict]) -> str:
    """통합 페이지 맨 아래 💡 결론 — 메인 문제에 이어 '그래서 무엇을 해야 하나'에 답한다. 인자 = strategy() 의 앞 두 값."""
    lows = sorted(r["low"] for r in rows)
    return (f"<b>부동산담보대출 증가를 관리하고 배당을 조정하면 자본 완충력을 되찾을 수 있습니다.</b> 지금대로라면 "
            f"{base_['scenario']} 수준의 위기에 BIS 비율이 {base_['low']:.2f}%까지 내려가지만, 대표 전략을 적용하면 "
            f"위기 시에도 {lows[0]:.1f}~{lows[-1]:.1f}%를 지킵니다.")  # fmt: skip
