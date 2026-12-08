"""페이지 질문과 결론 문장 — 각 페이지가 답하는 질문(제목 아래 타원)과 하단 💡 결론 상자의 답.

- 답에 들어가는 숫자는 모두 data · model 에서 계산한다 (페이지 파일에 숫자를 쓰지 않는다).
- 통합 페이지만 메인 문제(고정 문구)를 기업 소개 아래에 둔다 (ui.problem_box).
- 원인 분석 · 위기상황분석 · 전략 시뮬레이터의 결론은 화면에서 고른 값(구간 · 시나리오 · 전략)에 따라 바뀐다.
- 결론 문장은 HTML(<b>)을 쓸 수 있다. 화면에는 ui.conclusion() 으로 그린다.
"""

from __future__ import annotations

import pandas as pd

from core import data, fin, model, ui

# ---- 페이지별 질문 (제목 아래 타원) ----
QUESTIONS = {
    "통합": "무엇이 문제인가?",
    "재무 지표": "지금 재무 상태에서 무엇이 나빠지고 있나?",
    "위기상황분석": "위기가 오면 자본이 버틸 수 있나?",
    "원인 분석": "BIS 비율은 왜 내려왔나?",
    "전략 시뮬레이터": "무엇을 하면 자본 완충력을 되찾을 수 있나?",
}

# 메인 문제 — 분석 결론 문장 (DB 값이 아닌 팀 분석 결론, 통합 페이지 기업 소개 아래)
MAIN_PROBLEM = (
    "자본 수준은 양호하지만 <b>부동산 여신 편중으로 건전성과 수익성이 나빠져 자본 완충력이 약해지고 있습니다.</b>"
)

_BIS_LINES = data.METRICS["BIS비율"]["lines"]  # {"규제 최저": 8.0, "당국 권고": 11.0}
REG_MIN, REG_REC = _BIS_LINES["규제 최저"], _BIS_LINES["당국 권고"]


def _join(clauses: list[tuple[str, str]]) -> str:
    """(이어지는 꼴, 끝나는 꼴) 목록 → 한 문장. 예: '…넘고, …밑돌며, …최저입니다.'"""
    if not clauses:
        return ""
    return ", ".join([c for c, _ in clauses[:-1]] + [clauses[-1][1]])


# ============================================================================
# 📈 재무 지표 — 신호 카드 4개 아래 결론
# ============================================================================
def financials() -> str:
    npl = data.series("고정이하여신비율")
    roa, core = data.series("ROA"), data.series("구조적이익률")
    _, n_npl = model.run_from(npl > fin.NPL_LINE)
    _, n_roa = model.run_from(roa < core)

    mon = data.latest()[-3:]
    lq = model.same_month(data.series("유동성비율"), mon)
    liq_low = len(lq) > 1 and lq.iloc[-1] == lq.min()

    if n_npl and n_roa:
        lead = "건전성과 수익성이 함께 나빠지고 있습니다."
    elif n_npl:
        lead = "건전성이 나빠지고 있습니다."
    elif n_roa:
        lead = "수익성이 나빠지고 있습니다."
    else:
        lead = "건전성 · 수익성 지표는 아직 기준 안에 있습니다."

    clauses = []
    if n_npl:
        t = f"부실 여신 비율은 {n_npl}분기째 {fin.NPL_LINE:g}%를 넘"
        clauses.append((t + "고", t + "고 있습니다"))
    if n_roa:
        t = f"ROA는 본업 이익률을 {n_roa}분기 연속 밑돌"
        clauses.append((t + "며", t + "고 있습니다"))
    if liq_low:
        t = f"{int(mon[1:])}월 유동성비율은 기간 최저"
        clauses.append((t + "이며", t + "입니다"))
    body = _join(clauses)

    _, _, gnow = data.bench_gap("BIS비율")
    dec = model.longest_decline(data.series("BIS비율"))
    since = f" {dec['q0']} 이후 크게 내려와" if dec else ""
    if gnow > 0:
        cap = f"자본(BIS 비율)은 아직 업계보다 {gnow:.1f}%p 높지만{since} 격차가 줄고 있습니다."
    else:
        cap = f"자본(BIS 비율)도 업계보다 {abs(gnow):.1f}%p 낮아졌습니다."
    return f"<b>{lead}</b> " + (f"{body}. " if body else "") + cap


# ============================================================================
# 🔍 원인 분석 — 고른 구간(누적 · 반기)에 대한 답
# ============================================================================
def drivers(p: pd.Series, b: pd.Series, span: str) -> str:
    label = data.contrib_labels()
    real = [c for c in data.CONTRIB_VARS if pd.notna(p[c])]
    worst = min(real, key=lambda c: p[c])
    best = max(real, key=lambda c: p[c])
    same = "같은 방향이었습니다." if (b.dbis > 0) == (p.dbis > 0) else "<b>반대 방향</b>이었습니다."
    bench = f"같은 기간 {data.BENCH}은 {b.dbis:+.2f}%p로 {same}"

    if p.dbis < 0:
        change = "증가" if worst.startswith("rwa_") else "감소"
        share = ""
        if worst.startswith("rwa_") and p.total_rwa < 0 and p[worst] < 0:
            share = f"로, 위험가중자산 하락 기여의 {p[worst] / p.total_rwa * 100:.0f}%를 차지합니다"
        text = (
            f"<b>{label[worst]} {change}가 가장 큰 이유입니다.</b> {span} BIS 비율은 {p.dbis:+.2f}%p 하락했고, "
            f"가장 크게 끌어내린 항목은 {label[worst]}({p[worst]:+.2f}%p)" + (share + "." if share else "입니다.")
        )
        if p[best] > 0:
            text += f" 가장 크게 받친 항목은 {label[best]}({p[best]:+.2f}%p)이지만 하락을 다 메우지 못했습니다."
        return f"{text} {bench}"

    text = (
        f"<b>이 구간에는 BIS 비율이 {p.dbis:+.2f}%p 올랐습니다.</b> "
        f"가장 크게 올린 항목은 {label[best]}({p[best]:+.2f}%p)입니다."
    )
    if p[worst] < 0:
        text += f" 가장 크게 낮춘 항목은 {label[worst]}({p[worst]:+.2f}%p)입니다."
    return f"{text} {bench}"


# ============================================================================
# ⚡ 위기상황분석 — 고른 시나리오 · 전략에 대한 답
# ============================================================================
def stress(
    sc: str,
    base: dict,
    after: dict | None = None,
    strategy: model.Strategy | None = None,
    past: pd.DataFrame | None = None,
) -> str:
    """past: model.past_compare(sc) — 있으면 '과거보다 약해졌다'를 같은 충격의 과거 하락폭과 비교해 말한다."""
    if after is not None and strategy is not None:
        diff = after["low"] - base["low"]
        if diff > 0.005:
            return (
                f"<b>'{strategy.name}' 전략을 적용하면 같은 위기에도 더 잘 버팁니다.</b> {sc}에서 최저 BIS 비율이 "
                f"{after['low']:.2f}%로, 현상 유지({base['low']:.2f}%)보다 {diff:+.2f}%p 높게 지켜집니다."
            )
        return (
            f"<b>'{strategy.name}' 전략으로는 위기 시 BIS 비율이 나아지지 않습니다.</b> {sc}에서 최저 BIS 비율은 "
            f"{after['low']:.2f}%로, 현상 유지({base['low']:.2f}%) 대비 {diff:+.2f}%p입니다."
        )

    low = base["low"]
    prev = past[~past["now"]] if past is not None else None
    worst_now = prev is not None and len(prev) and base["drop"] < prev["drop"].min() - 0.005
    if low < REG_MIN:
        lead = f"위기가 오면 자본이 규제 최저({REG_MIN:g}%) 아래로 떨어집니다."
    else:
        where = "규제 기준 위에서" if low >= REG_REC else f"규제 최저({REG_MIN:g}%) 위에서는"
        if worst_now:
            lead = f"위기가 와도 자본은 {where} 버티지만, 충격을 견디는 힘은 과거보다 약해졌습니다."
        elif base["cum_ni"] < 0:
            lead = f"위기가 와도 자본은 {where} 버티지만, 위기 내내 자본이 줄어듭니다."
        else:
            lead = f"위기가 와도 자본은 {where} 버팁니다."
    text = (
        f"<b>{lead}</b> {sc} 수준의 위기가 오면 BIS 비율은 3년간 {base['drop']:+.2f}%p 내려가 "
        f"{base['low_q']}에 {low:.2f}%가 됩니다."
    )
    if prev is not None and len(prev):
        parts = [f"{r.quarter} 기준 {r.drop:+.2f}%p" if r.drop < -0.005 else f"{r.quarter} 기준 하락 없음"
                 for r in prev.itertuples()]  # fmt: skip
        listed = ", ".join(parts)
        if worst_now:  # 'OO 기준 하락 없음으로' · 'OO 기준 -1.74%p로' 에 이어 한 문장으로
            josa = "으로" if listed.endswith("없음") else "로"
            text += f" 같은 충격을 과거 재무 상태에 적용하면 {listed}{josa} 지금의 하락폭이 가장 큽니다."
        else:
            text += f" 같은 충격을 과거 재무 상태에 적용하면 {listed}입니다."
    if base["cum_ni"] < 0:
        text += " 3년간 이익으로 충격을 흡수하지 못해 손실이 그대로 자본을 깎기 때문입니다."
    return text


# ============================================================================
# 🎛️ 전략 시뮬레이터 — 지금 설정한 전략에 대한 답 (평상시 BIS · 위기 시 최저 BIS)
# ============================================================================
def simulator(strategy: model.Strategy, res: dict, base_n: dict) -> str:
    sc = data.SCENARIOS[0]
    ref = model.base()["dividend_ref"]
    low = model.stress_summary(sc, strategy)["low"]
    base_low = model.stress_summary(sc)["low"]
    diff = res["bis"] - base_n["bis"]

    cut, retain = strategy.rwa_cut > 1, res["retain"] > 1
    if not cut and not retain:
        return (
            f"<b>현상 유지로는 완충력이 회복되지 않습니다.</b> {sc} 수준의 위기가 오면 BIS 비율은 최저 {base_low:.2f}%까지 "
            "내려갑니다. 위에서 위험자산 감축이나 배당 조정을 넣으면 그 효과를 여기에서 답합니다."
        )

    how = []
    if cut:
        how.append(f"위험가중자산 {ui.eok(strategy.rwa_cut)} 감축")
    if strategy.years:
        keep = abs(strategy.dividend - ref) < 1
        how.append(
            f"{strategy.years}년간 " + ("기존 배당 유지" if keep else f"배당 연 {strategy.dividend / ui.E:.1f}억")
        )
    elif strategy.dividend < ref - 1:
        how.append(f"배당 연 {strategy.dividend / ui.E:.1f}억으로 축소")
    how_txt = " · ".join(how)

    if diff > 0.005 and low > base_low + 0.005:
        means = (
            "위험자산을 줄이고 이익을 자본으로 쌓으면"
            if cut and retain
            else ("위험자산을 줄이면" if cut else "이익을 자본으로 쌓으면")
        )
        return (
            f"<b>{means} 완충력을 되찾을 수 있습니다.</b> '{strategy.name}' 전략({how_txt})으로 평상시 BIS 비율은 "
            f"{res['bis']:.2f}%로 지금보다 {diff:+.2f}%p 높아지고, {sc} 수준의 위기에도 최저 {low:.2f}%를 지킵니다"
            f"(현상 유지 {base_low:.2f}%)."
        )
    return (
        f"<b>이 조건으로는 완충력이 회복되지 않습니다.</b> '{strategy.name}' 전략({how_txt})으로 평상시 BIS 비율은 "
        f"{res['bis']:.2f}%(지금 대비 {diff:+.2f}%p), {sc} 수준의 위기 시 최저 {low:.2f}%(현상 유지 {base_low:.2f}%)입니다."
    )
