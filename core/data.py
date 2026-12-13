"""데이터 읽기 — 모든 페이지는 이 모듈을 통해서만 데이터를 읽는다.

연결 방식: supabase-py (Supabase API)
- 접속 정보는 .streamlit/secrets.toml 의 [supabase] url · key 에서 읽는다 (커밋 금지).
- 대시보드에는 publishable(anon) 키만 쓴다. secret(service_role) 키는 절대 넣지 않는다.
- 페이지에서 supabase 클라이언트를 직접 쓰지 않고, 이 모듈에 만든 조회 함수만 호출한다.

Supabase 테이블 (금액 = 백만원, 비율 = %)
- metrics          재무 지표 분기 시계열 — 푸른저축은행(팀 시계열 + FISIS 커버리지) · 타 저축은행 평균(FISIS 78개)
- bis_contrib      BIS 기여도 분해 — 누적(2021.06→2026.06) · 반기 10개 구간
- stress_base      위기상황분석 2026.06 기준 — 시나리오 2개 × step 0~6 (0 = 출발점)
- stress_solution  솔루션 적용 위기상황분석 — 솔루션 1(회복·강화·최고) · 솔루션 2(단기·중기·장기)
- stress_past      과거 시점 위기상황분석 — 기준 시점(2009.12 · 2021.12) × 시나리오 2개 × step 0~6
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
from postgrest.exceptions import APIError
from supabase import Client, create_client

TTL = 60 * 60  # 조회 결과 캐시 1시간 — DB 값을 바꾼 뒤 바로 보려면 앱 메뉴의 'Clear cache'
PAGE_SIZE = 1000  # Supabase 가 한 번에 돌려주는 최대 행 수

# 테이블별 기본키 — 나눠 읽을 때 순서가 섞이지 않도록 이 순서로 정렬해서 읽는다
TABLES: dict[str, list[str]] = {
    "metrics": ["quarter", "entity", "metric"],
    "bis_contrib": ["entity", "period_start", "period_end", "item"],
    "stress_base": ["base_quarter", "scenario", "step", "item"],
    "stress_solution": ["base_quarter", "case_code", "scenario", "step", "item"],
    "stress_past": ["base_quarter", "scenario", "step", "item"],
}
NUMERIC = {"value", "n_banks", "item_order", "step", "solution_no", "case_order"}


# ----------------------------------------------------------------------------
# Supabase 연결
# ----------------------------------------------------------------------------
@st.cache_resource
def get_client() -> Client:
    """Supabase 클라이언트 — 앱 전체에서 하나만 만들어 재사용한다."""
    cfg = st.secrets["supabase"]
    return create_client(cfg["url"], cfg["key"])


def check_connection() -> tuple[bool, str]:
    """Supabase 연결 확인 — (성공 여부, 설명). 대시보드 테이블 하나를 1행만 읽어 본다."""
    try:
        cfg = st.secrets.get("supabase")
    except Exception:  # secrets.toml 파일 자체가 없을 때
        cfg = None
    if not cfg or not cfg.get("url") or not cfg.get("key"):
        return False, ".streamlit/secrets.toml 에 [supabase] url · key 를 채워 주십시오 (secrets.toml.example 참고)."
    try:
        get_client().table("metrics").select("quarter").limit(1).execute()
    except APIError as e:
        return False, f"Supabase 오류 ({e.code}): {e.message}"
    except Exception as e:  # 주소 오류 · 네트워크 끊김 등
        return False, f"Supabase 연결 실패: {e}"
    return True, "Supabase 연결 성공"


@st.cache_data(ttl=TTL, show_spinner="데이터를 불러오는 중…")
def fetch_table(table: str) -> pd.DataFrame:
    """테이블 전체를 읽어 DataFrame 으로 — 1,000행씩 나눠 읽고, 숫자 열은 숫자로 바꾼다."""
    query = get_client().table(table)
    rows: list[dict] = []
    total = None
    while total is None or len(rows) < total:
        q = query.select("*", count="exact")
        for col in TABLES[table]:
            q = q.order(col)
        res = q.range(len(rows), len(rows) + PAGE_SIZE - 1).execute()
        total = res.count if res.count is not None else len(rows) + len(res.data)
        if not res.data:
            break
        rows.extend(res.data)
    df = pd.DataFrame(rows)
    for col in NUMERIC & set(df.columns):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


# ----------------------------------------------------------------------------
# 1. 재무 지표 (metrics)
# ----------------------------------------------------------------------------
COMPANY = "푸른저축은행"
BENCH = "타 저축은행 평균"  # metrics · bis_contrib 의 entity 값
BENCH_LABEL = "업계 평균"  # 화면 표시명 (FISIS 타 저축은행 78개)
# 업계 비교에 쓰는 지표 이름 — 커버리지는 극단값(최대 7,251%) 때문에 중앙값과 비교
BENCH_METRIC = {"커버리지비율": "커버리지비율(중앙값)"}

# 지표 메타: 단위, 영역, 좋은 방향(+1 높을수록 / -1 낮을수록), 기준선
METRICS = {
    "당기순이익": dict(unit="백만원", area="수익성", better=+1, lines={}),
    "ROA": dict(unit="%", area="수익성", better=+1, lines={}),
    "구조적이익률": dict(unit="%", area="수익성", better=+1, lines={}),
    "NIM": dict(unit="%", area="수익성", better=+1, lines={}),
    "ROE": dict(unit="%", area="수익성", better=+1, lines={}),
    "유동성비율": dict(unit="%", area="유동성", better=+1, lines={"규제 기준": 100.0}),
    "예대율": dict(unit="%", area="유동성", better=-1, lines={"규제 한도": 100.0}),
    "자금조달갭": dict(unit="", area="유동성", better=+1, lines={}),
    "고정이하여신비율": dict(unit="%", area="자산건전성", better=-1, lines={}),
    "연체율": dict(unit="%", area="자산건전성", better=-1, lines={}),
    "손실위험도가중여신비율": dict(unit="%", area="자산건전성", better=-1, lines={}),
    "커버리지비율": dict(unit="%", area="자산건전성", better=+1, lines={}),
    # 대출 구성 — FISIS 대출금 운용(담보별): 부동산 = A2 ÷ E, 담보·보증 = (A + B) ÷ E
    "부동산담보대출 비중": dict(unit="%", area="자산건전성", better=-1, lines={}),
    "담보·보증대출 비중": dict(unit="%", area="자산건전성", better=-1, lines={}),
    "BIS비율": dict(unit="%", area="자본적정성", better=+1, lines={"규제 최저": 8.0, "당국 권고": 11.0}),
}


def metrics() -> pd.DataFrame:
    return fetch_table("metrics")


def quarters() -> list[str]:
    """푸른저축은행 데이터가 있는 분기 (오름차순, 'YYYY.MM')."""
    m = metrics()
    return sorted(m.loc[m.entity == COMPANY, "quarter"].unique())


def latest() -> str:
    return quarters()[-1]


def prev_quarter(q: str, n: int = 1) -> str:
    qs = quarters()
    return qs[max(qs.index(q) - n, 0)]


def quarters_between(start: str, end: str) -> list[str]:
    qs = quarters()
    return qs[qs.index(start) : qs.index(end) + 1]


def series(metric: str, entity: str = COMPANY, start: str | None = None, end: str | None = None) -> pd.Series:
    """지표 분기 시계열 (index = 분기). 업계 평균 커버리지는 중앙값을 돌려준다."""
    m = metrics()
    name = BENCH_METRIC.get(metric, metric) if entity == BENCH else metric
    s = m[(m.metric == name) & (m.entity == entity)].set_index("quarter")["value"]
    qs = quarters_between(start, end) if start else quarters()
    return s.reindex(qs).dropna()


def value(metric: str, quarter: str | None = None, entity: str = COMPANY) -> float:
    return float(series(metric, entity).get(quarter or latest(), np.nan))


def bench_gap(metric: str, start: str | None = None, end: str | None = None) -> tuple[float, str, float]:
    """푸른 − 업계 격차의 최대값, 그 시점, 끝 분기 격차 (기간을 주면 그 안에서만)."""
    gap = (series(metric, COMPANY, start, end) - series(metric, BENCH, start, end)).dropna()
    return float(gap.max()), str(gap.idxmax()), float(gap.iloc[-1])


# 분석 메모 — 시계열 차트에 음영으로 표시하는 구간 (DB 값이 아닌 분석 해석)
SHADES = {"부실채권 매각·상각": ("2025.03", "2025.09")}

# 한국신용평가 신용평가보고서 — 통합 페이지 결론 상자 아래 외부 평가 출처
KIS_SOURCE = "한국신용평가 ㈜푸른저축은행 신용평가보고서 (2026.08.31)"


# 금융용어 챗봇 — 화면별 추천 용어 (사이드바 챗봇 카드의 '이 화면의 용어' 버튼, 키 = 페이지 제목)
PAGE_TERMS: dict[str, list[str]] = {
    "통합": ["ROA", "고정이하여신비율", "BIS 비율"],
    "재무 지표": ["구조적이익률", "순이자마진(NIM)", "예대율"],
    "위기상황분석": ["대손비용", "부동산PF", "순이익"],
    "원인 분석": ["BIS 비율", "자기자본", "위험가중자산(RWA)"],
    "전략 시뮬레이터": ["위험가중자산(RWA)", "자기자본", "부동산담보대출"],
}


# ----------------------------------------------------------------------------
# 2. 위기상황분석 (stress_base · stress_solution)
# ----------------------------------------------------------------------------
SCENARIOS = ["레고랜드 사태", "저축은행 사태"]  # 화면 표시 순서 (DB scenario 값)
SHOCK_DESC = {
    "레고랜드 사태": "금리 급등으로 이자비용 급증 + 부동산 PF 부실로 대손비용 증가",
    "저축은행 사태": "PF 대출 부실로 대손비용 증가 + 비이자손익 하락",
}
RATE_ITEMS = {  # stress_base item → 표시명 (반기 %, 업계 변화폭 적용 후)
    "int_income_rate": "이자수익률",
    "int_expense_rate": "이자비용률",
    "nonint_rate": "비이자손익률",
    "credit_cost_rate": "대손비용률",
}


def stress_base() -> pd.DataFrame:
    return fetch_table("stress_base")


def stress_solution() -> pd.DataFrame:
    return fetch_table("stress_solution")


def stress_past() -> pd.DataFrame:
    """과거 시점에 같은 충격을 준 위기상황분석 (기준 시점별 · 시나리오별 · step 0~6)."""
    return fetch_table("stress_past")


def stress_start() -> str:
    """위기상황분석 출발 시점 (예: '2026.06')."""
    return str(stress_base()["base_quarter"].iloc[0])


def base_value(item: str) -> float:
    """위기상황분석 출발 시점(step 0)의 값 — 시나리오와 무관."""
    d = stress_base()
    return float(d[(d.step == 0) & (d.item == item)]["value"].iloc[0])


def stress_item(item: str, scenario: str) -> pd.Series:
    """시나리오별 항목 경로 (index = step 0~6)."""
    d = stress_base()
    return d[(d.scenario == scenario) & (d.item == item)].set_index("step")["value"].sort_index()


def stress_steps(scenario: str) -> pd.DataFrame:
    """step 별 적용 분기 · 충격 분기 (index = step)."""
    d = stress_base()
    d = d[(d.scenario == scenario) & (d.item == "bis")].set_index("step").sort_index()
    return d[["projected_period", "shock_period"]]


def shock_span(scenario: str) -> str:
    """시나리오가 재현한 과거 위기 기간 (예: '2022.06 ~ 2024.12')."""
    s = stress_steps(scenario).shock_period.dropna()
    return f"{s.iloc[0]} ~ {s.iloc[-1]}"


def solution_value(case_code: str, item: str, scenario: str | None = None, step: int = 0) -> float:
    d = stress_solution()
    d = d[(d.case_code == case_code) & (d.item == item) & (d.step == step)]
    if scenario:
        d = d[d.scenario == scenario]
    return float(d["value"].iloc[0])


def solution_path(case_code: str, scenario: str, item: str = "bis") -> pd.Series:
    d = stress_solution()
    return (
        d[(d.case_code == case_code) & (d.scenario == scenario) & (d.item == item)]
        .set_index("step")["value"]
        .sort_index()
    )


# ----------------------------------------------------------------------------
# 3. BIS 기여도 분해 (bis_contrib)
# ----------------------------------------------------------------------------
CONTRIB_ITEMS = [  # 워터폴 · 비교 차트에 쓰는 항목 (item 코드)
    "cap_paidin", "cap_retained", "cap_deduction", "sup_allowance", "sup_valuation", "cap_residual",
    "rwa_3", "rwa_4", "rwa_5", "rwa_6", "rwa_residual",
]  # fmt: skip
CONTRIB_VARS = [c for c in CONTRIB_ITEMS if not c.endswith("_residual")]  # 잔차는 변수가 아니므로 뺀 항목


def contrib_labels() -> dict[str, str]:
    """항목 코드 → 화면 이름. DB 이름의 번호 기호(③ 등)와 가중치 괄호('(100%)')는 떼고 변수 이름만 쓴다."""
    d = fetch_table("bis_contrib")
    clean = d["item_label"].str.replace(r"^[①-⑩]\s*", "", regex=True).str.replace(r"\s*\(\d+%\)$", "", regex=True)
    clean = clean.str.replace(r"BIS(?!\s*비율)", "BIS 비율", regex=True)  # 화면 표기 통일: '시작 BIS' → '시작 BIS 비율'
    return dict(zip(d["item"], clean, strict=False))


def contrib_wide() -> pd.DataFrame:
    """구간 × 항목 넓은 표 — 열: period_type, entity, period_label, period_start, period_end + item 코드."""
    d = fetch_table("bis_contrib")
    keys = ["period_type", "entity", "period_label", "period_start", "period_end"]
    w = d.pivot_table(index=keys, columns="item", values="value").reset_index()
    w.columns.name = None
    return w.sort_values(["period_type", "period_end", "entity"]).reset_index(drop=True)
