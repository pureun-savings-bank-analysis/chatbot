"""계산기 및 재무지표 산식 — 위기상황분석(스트레스 테스트) · 솔루션 시뮬레이션 · 인사이트 계산.

규칙
- 화면(streamlit) 코드를 넣지 않는다. 데이터는 core.data 에서만 받는다.
- 기준값 · 프리셋은 DB 값에서 도출하고, DB 에 없는 분석 가정만 아래 '가정' 상수로 둔다.
- verify_against_db() 로 이 산식의 결과가 DB(팀 계산 결과)와 같은지 대조한다.
금액 단위: 백만원 (화면 표시는 억원)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

from core import data

# ---- 분석 가정 (DB 에 없는 값 — 출처: 팀 분석 정리 PDF) ----
AVG_NI = 13_937.7  # 평상시 가정 순이익 = 2023~2025 연평균 (백만원)
SOL2_YEARS = 3  # 솔루션 2 중기 · 장기: 평상시 내부유보 누적 연수
# 솔루션 1 목표 BIS = 과거 실제 달성 시점의 BIS (값은 metrics 에서 읽음)
SOL1_TARGETS = {"회복": "2025.06", "강화": "2024.06", "최고 수준 회복": "2021.06"}
# 프리셋 이름 → stress_solution 의 case_code (팀 CSV '솔루션1'=PDF 솔루션 2, '솔루션2'=PDF 솔루션 1)
CASE_CODE = {
    "회복": "회복",
    "강화": "강화",
    "최고 수준 회복": "최고",
    "단기 집중위험 조정": "단기",
    "중기 위험자산 정상화": "중기",
    "중기 자본확충 병행": "장기",
}


def base() -> dict:
    """위기상황분석 출발 시점(2026.06)의 기준값 — stress_base step 0."""
    v = data.base_value
    return dict(
        capital=v("total_capital"),
        rwa=v("total_rwa"),
        bis=v("bis"),
        total_assets=v("total_assets"),
        sga=v("sga"),  # 반기 판관비
        tax=v("tax_rate") / 100,
        dividend_ref=v("dividend_cap"),  # 기준 연간 배당 (2025 사업연도)
        ni_h1=v("net_income"),  # 2026 상반기 순이익
        re_loan=v("ra_re_loan"),  # ④ 부동산담보대출 (가중치 100%)
        other_loan=v("ra_other_loan"),  # ⑤ 기타 잔여대출
        other_sec=v("ra_securities") + v("ra_tangible"),  # ⑥ 기타 유가증권 · 유형자산
    )


def sol1_dividend() -> float:
    """솔루션 1 배당 = 2024 사업연도 실제 배당 (stress_solution 회복 케이스의 기준 배당)."""
    return data.solution_value("회복", "dividend", data.SCENARIOS[0])


# ----------------------------------------------------------------------------
# 전략
# ----------------------------------------------------------------------------
@dataclass
class Strategy:
    name: str = "현상 유지"
    group: str = ""
    cut4: float = 0.0  # ④ 부동산담보대출 RWA 감축 (백만원)
    cut5: float = 0.0  # ⑤ 기타 잔여대출 RWA 감축
    cut6: float = 0.0  # ⑥ 기타 유가증권 · 유형자산 RWA 감축
    dividend: float | None = None  # 연간 현금배당 상한 (None = 기준 배당)
    years: int = 0  # 평상시 내부유보 누적 연수
    desc: str = ""

    def __post_init__(self) -> None:
        if self.dividend is None:
            self.dividend = base()["dividend_ref"]

    @property
    def rwa_cut(self) -> float:
        return self.cut4 + self.cut5 + self.cut6

    def to_dict(self) -> dict:
        return asdict(self)


def _split46(total: float) -> tuple[float, float]:
    """RWA 감축액을 부동산담보대출 : 기타 유가증권·유형자산 잔액 비율로 배분 (솔루션 1 방식)."""
    b = base()
    w4 = b["re_loan"] / (b["re_loan"] + b["other_sec"])
    return total * w4, total * (1 - w4)


def inverse_target(target_bis: float, dividend: float) -> dict:
    """솔루션 1 — 목표 BIS 비율 달성에 필요한 RWA 감축액 역산 (dividend = 연간 배당, 백만원)."""
    b = base()
    capital = b["capital"] + (b["dividend_ref"] - dividend)
    rwa_need = capital / (target_bis / 100)
    cut = b["rwa"] - rwa_need
    c4, c6 = _split46(cut)
    return dict(capital=capital, rwa=rwa_need, cut=cut, cut4=c4, cut6=c6)


def presets() -> dict[str, Strategy]:
    """전략 프리셋 — 목표 BIS 비율 · 감축액 · 배당을 DB 값에서 도출."""
    b = base()
    g1, g2 = "솔루션 1 · 목표 BIS 비율 회복", "솔루션 2 · 단계별 리스크 관리"
    out = {"현상 유지": Strategy("현상 유지", desc="전략 미적용 (위기상황분석 1)")}
    div1 = sol1_dividend()
    for name, q in SOL1_TARGETS.items():
        tgt = data.value("BIS비율", q)
        r = inverse_target(tgt, div1)
        out[name] = Strategy(name, g1, cut4=r["cut4"], cut6=r["cut6"], dividend=div1,
                             desc=f"목표 BIS 비율 {tgt:.2f}% — {q} 실제 달성 수준")  # fmt: skip
    sc = data.SCENARIOS[0]
    cut_short = b["rwa"] - data.solution_value("단기", "total_rwa", sc)  # ④ 2026 상반기 증가분
    cut_mid = b["rwa"] - data.solution_value("중기", "total_rwa", sc)  # ④ + ⑥
    out["단기 집중위험 조정"] = Strategy("단기 집중위험 조정", g2, cut4=cut_short,
                                    desc="2026 상반기 부동산담보대출 증가분 관리")  # fmt: skip
    out["중기 위험자산 정상화"] = Strategy("중기 위험자산 정상화", g2, cut4=cut_short, cut6=cut_mid - cut_short,
                                     years=SOL2_YEARS, desc="부동산담보대출 · 기타 유가증권 위험 관리 + 3년간 기존 배당 유지")  # fmt: skip
    out["중기 자본확충 병행"] = Strategy("중기 자본확충 병행", g2, cut4=cut_short, cut6=cut_mid - cut_short,
                                   dividend=data.solution_value("장기", "dividend", sc), years=SOL2_YEARS,
                                   desc="중기 위험자산 관리 + 3년간 배당 50% 축소")  # fmt: skip
    return out


def normal_bis(s: Strategy) -> dict:
    """평상시 목표 BIS 비율 — 배당 절감분을 출발 자본에 유보 + 누적 내부유보(연수 × (가정 순이익 − 배당))."""
    b = base()
    retain = (b["dividend_ref"] - s.dividend) + s.years * (AVG_NI - s.dividend)
    capital = b["capital"] + retain
    rwa = b["rwa"] - s.rwa_cut
    return dict(capital=capital, rwa=rwa, bis=capital / rwa * 100, retain=retain)


# ----------------------------------------------------------------------------
# 위기상황분석
# ----------------------------------------------------------------------------
def stress_path(scenario: str, s: Strategy | None = None) -> pd.DataFrame:
    """출발점(2026.06) · 업계 변화폭 적용 · 반기 6개 경로.

    세전이익 = 총자산 × (이자수익률 − 이자비용률 + 비이자손익률 − 대손비용률) − 판관비
    법인세 = max(세전이익, 0) × 유효세율, 배당 = 12월에만 min(연간 순이익, 배당 상한) (적자면 0)
    전략: RWA 감축 + 배당 상한 변경 (기준 배당 대비 절감분은 출발 자본에 유보)
    """
    b = base()
    s = s or Strategy()
    rates = {k: data.stress_item(k, scenario) for k in data.RATE_ITEMS}
    labels = data.stress_steps(scenario).projected_period
    cap = b["capital"] + (b["dividend_ref"] - s.dividend)
    rwa = b["rwa"] - s.rwa_cut
    rows = [dict(step=0, quarter=labels[0], ni=b["ni_h1"], dividend=0.0, capital=cap, bis=cap / rwa * 100)]
    ni_h1 = b["ni_h1"]
    for i in range(1, len(labels)):
        r = {k: rates[k][i] for k in rates}
        margin = r["int_income_rate"] - r["int_expense_rate"] + r["nonint_rate"] - r["credit_cost_rate"]
        pre = b["total_assets"] * margin / 100 - b["sga"]
        ni = pre - max(pre, 0) * b["tax"]
        q = labels[i]
        div = 0.0
        if q.endswith(".12"):
            div = max(0.0, min(ni_h1 + ni, s.dividend))
        else:
            ni_h1 = ni
        cap = cap + ni - div
        rows.append(dict(step=i, quarter=q, ni=ni, dividend=div, capital=cap, bis=cap / rwa * 100))
    return pd.DataFrame(rows)


def stress_summary(scenario: str, s: Strategy | None = None) -> dict:
    p = stress_path(scenario, s)
    start, low = p.bis.iloc[0], p.bis.min()
    return dict(
        start=start,
        low=low,
        low_q=p.loc[p.bis.idxmin(), "quarter"],
        drop=low - start,
        end=p.bis.iloc[-1],
        cum_ni=p.ni.iloc[1:].sum(),
    )


def _pretax_roa(v) -> float:
    """반기 세전 ROA(%) = 이자수익률 − 이자비용률 + 비이자손익률 − 대손비용률 − 판관비/총자산 (충격 전 이익 체력)."""
    return (v("int_income_rate") - v("int_expense_rate") + v("nonint_rate") - v("credit_cost_rate")
            - v("sga") / v("total_assets") * 100)  # fmt: skip


def profit_breakdown() -> dict:
    """위기상황분석 출발 시점(stress_base step 0)의 이익 체력 분해 — 반기 · 세전 · 총자산 대비 %.

    core = 이자수익률 − 이자비용률 + 비이자손익률, sga = 판관비율, pre = 대손 전 이익, credit = 대손비용률, roa = 세전 ROA
    """
    v = data.base_value
    core = v("int_income_rate") - v("int_expense_rate") + v("nonint_rate")
    sga = v("sga") / v("total_assets") * 100
    pre = core - sga
    credit = v("credit_cost_rate")
    return dict(quarter=data.stress_start(), core=core, sga=sga, pre=pre, credit=credit, roa=pre - credit)


def past_compare(scenario: str) -> pd.DataFrame:
    """같은 시나리오 충격을 과거 기준 시점(stress_past)과 지금(stress_base)에 준 결과 — 기준 시점 오름차순.

    열: quarter, start(출발 BIS), low(3년 중 최저 BIS), drop(low − start, 출발 아래로 안 내려가면 0), roa(충격 전 반기 세전 ROA), now
    """
    d = data.stress_past()
    rows = []
    for q, g in d[d.scenario == scenario].groupby("base_quarter"):
        bis = g[g["item"] == "bis"].set_index("step")["value"].sort_index()
        s0 = g[g.step == 0].set_index("item")["value"]
        rows.append(dict(quarter=str(q), start=float(bis.iloc[0]), low=float(bis.min()),
                         roa=_pretax_roa(lambda k, s0=s0: float(s0[k])), now=False))  # fmt: skip
    cur = stress_summary(scenario)
    rows.append(dict(quarter=data.stress_start(), start=cur["start"], low=cur["low"], roa=_pretax_roa(data.base_value),
                     now=True))  # fmt: skip
    out = pd.DataFrame(rows).sort_values("quarter").reset_index(drop=True)
    out["drop"] = (out["low"] - out["start"]).clip(upper=0.0)
    return out


def verify_against_db(tol: float = 0.01) -> pd.DataFrame:
    """이 산식으로 다시 계산한 BIS 비율 경로가 DB(팀 계산 결과)와 같은지 대조 (%p 차이)."""
    ps = presets()
    out = []
    for name, s in ps.items():
        for sc in data.SCENARIOS:
            ours = stress_path(sc, s).bis.to_numpy()
            if name == "현상 유지":
                theirs = data.stress_item("bis", sc).to_numpy()
            else:
                theirs = data.solution_path(CASE_CODE[name], sc).to_numpy()
            out.append(dict(strategy=name, scenario=sc, max_diff=float(abs(ours - theirs).max())))
    df = pd.DataFrame(out)
    df["ok"] = df.max_diff < tol
    return df


# ----------------------------------------------------------------------------
# 인사이트용 계산 (시계열 → 문장에 넣을 값)
# ----------------------------------------------------------------------------
def run_from(cond: pd.Series) -> tuple[str | None, int]:
    """끝 분기까지 cond 가 계속 참인 구간의 시작 분기와 분기 수 (끝 분기에 거짓이면 (None, 0))."""
    n = 0
    for ok in reversed(cond.tolist()):
        if not ok:
            break
        n += 1
    return (cond.index[-n] if n else None), n


def longest_decline(s: pd.Series) -> dict | None:
    """가장 긴 연속 하락 구간 — 시작 · 끝 분기와 값, 하락 분기 수."""
    best, run_start = None, None
    vals = s.dropna()
    for i in range(1, len(vals)):
        if vals.iloc[i] < vals.iloc[i - 1]:
            run_start = i - 1 if run_start is None else run_start
            n = i - run_start
            if best is None or n > best["n"]:
                best = dict(n=n, q0=vals.index[run_start], v0=vals.iloc[run_start], q1=vals.index[i], v1=vals.iloc[i])
        else:
            run_start = None
    return best


def same_month(s: pd.Series, month: str) -> pd.Series:
    """같은 월(예: '.06')끼리만 — 계절성이 있는 지표 비교용."""
    return s[[q.endswith(month) for q in s.index]]
