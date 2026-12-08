"""🎛️ 전략 시뮬레이터 — 이렇게 바꾸면 BIS 비율이 어떻게 되나?"""

import pandas as pd
import streamlit as st

from core import data, headline, model, ui

# ---- 페이지 공통 스타일 (상단 헤더 구분 · 상단 박스 헤더 · 조작부 하늘색 상자 · 3줄 프리셋 · 소제목 강조 · 결과 카드) ----
st.markdown(
    """
    <style>
    /* 상단 페이지 제목 영역 분리 (얇은 하단 구분선) */
    .st-key-sim_header {
        border-bottom: 1px solid #CBD5E1;
        padding-bottom: 12px;
        margin-bottom: 18px;
    }

    /* 01. 전략 조건 (조작부 상자) */
    .st-key-sim_control_box {
        background-color: #DEECF7;
        border: 1px solid #BCD5EE !important;
        border-radius: 20px;
        padding: 20px 22px 22px 22px;
    }

    /* 상단 메인 박스 헤더 (01 · 전략 조건 / 02 · 결과) */
    .sim-box-head {
        display: flex;
        align-items: center;
        gap: 10px;
        padding-bottom: 12px;
        margin-bottom: 14px;
        flex-wrap: wrap;
    }
    .sim-box-head-blue {
        border-bottom: 1.5px solid #B8D4F8;
    }
    .sim-box-head-gray {
        border-bottom: 1.5px solid #E2E8F0;
    }
    .sim-step-badge {
        background-color: #173A63;
        color: #FFFFFF;
        font-size: 0.82rem;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 7px;
        letter-spacing: 0.03em;
    }
    .sim-box-title {
        font-size: 1.22rem;
        font-weight: 800;
        color: #0F2744;
        letter-spacing: -0.01em;
    }

    /* 섹션 소제목 강조 (위험가중자산 감축 / 배당·내부유보) */
    .sim-sec-title {
        font-size: 0.98rem;
        font-weight: 700;
        color: #173A63;
        border-left: 4px solid #173A63;
        border-bottom: 1px solid #B8D4F8;
        padding: 2px 0 5px 10px;
        margin-top: 18px;
        margin-bottom: 10px;
    }

    /* 슬라이더 항목명은 소제목보다 한 단계 차분하게 */
    .st-key-sim_control_box [data-testid="stSlider"] label p {
        font-size: 0.9rem !important;
        font-weight: 500 !important;
        color: #334155 !important;
    }

    /* 3줄 프리셋 버튼 간격 및 글자 크기 정돈 */
    .st-key-sim_preset_group [data-testid="stVerticalBlock"] {
        gap: 0.35rem !important;
    }
    .st-key-sim_preset_group [data-baseweb="button-group"] button {
        font-size: 0.84rem !important;
        padding: 5px 10px !important;
    }

    /* 02. 결과 카드 */
    .st-key-sim_result_box {
        background-color: #F8FAFC;
        border-color: #CBD5E1 !important;
        border-radius: 20px;
        padding: 20px 22px 22px 22px;
    }
    .st-key-sim_result_box [data-testid="stMetric"] {
        background-color: #FFFFFF;
        border-radius: 14px;
    }

    /* 하단 목표 BIS 역산 카드 */
    .st-key-sim_inverse_box {
        background-color: #EBEBF0;
        border-color: #BDBDBD !important;
        border-radius: 16px;
        padding: 18px 22px 20px 22px;
        margin-top: 8px;
    }
    .inv-result-card {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 12px;
        padding: 12px 16px;
        margin-bottom: 10px;
        line-height: 1.55;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---- 맨 위 페이지 헤더 (구분선으로 본문과 분리) ----
with st.container(key="sim_header"):
    ui.page_header(
        "전략 시뮬레이터",
        "위험가중자산 감축과 배당 정책을 조정해 목표 BIS 비율을 계산합니다. "
        "여기서 고른 전략은 위기상황분석의 '전략 적용'에 그대로 연결됩니다.",
        question=headline.QUESTIONS["전략 시뮬레이터"],
    )

E = ui.E  # 백만원 → 억원
B = model.base()
PRESETS = model.presets()
DIV1 = model.sol1_dividend()
# 기타 잔여대출(cut5)은 화면에서 조정하지 않는다 (Strategy 기본값 0)
FIELDS = {"cut4": "sim_cut4", "cut6": "sim_cut6", "dividend": "sim_div", "years": "sim_years"}
MONEY = ("cut4", "cut6", "dividend")

# 프리셋 3줄 구성 (띄어쓰기 차이와 무관하게 PRESETS 키와 자동 매칭)
_norm_map = {k.replace(" ", ""): k for k in PRESETS}


def _pick_row(names: list[str]) -> list[str]:
    return [_norm_map[n.replace(" ", "")] for n in names if n.replace(" ", "") in _norm_map]


ROW1 = _pick_row(["현상유지"])
ROW2 = _pick_row(["회복", "강화", "최고수준회복"])
ROW3 = _pick_row(["단기 집중위험 조정", "중기 위험자산 정상화", "중기 자본확충 병행"])
ROW_KEYS = ("sim_preset_r1", "sim_preset_r2", "sim_preset_r3")

saved = st.session_state.get("strategy", PRESETS["중기 위험자산 정상화"].to_dict())


def _to_widget(s: dict) -> None:
    for f, k in FIELDS.items():
        st.session_state[k] = round(s[f] / E, 2) if f in MONEY else s[f]


if "sim_cut4" not in st.session_state:
    _to_widget(saved)
    st.session_state["sim_preset"] = saved["name"] if saved["name"] in PRESETS else None


def _on_preset_pick(picked_key: str) -> None:
    name = st.session_state.get(picked_key)
    for rk in ROW_KEYS:
        if rk != picked_key:
            st.session_state[rk] = None
    st.session_state["sim_preset"] = name
    if name in PRESETS:
        _to_widget(PRESETS[name].to_dict())


left, right = st.columns([1.05, 1.15], gap="medium")

# ---- 01 · 전략 조건 (하늘색 조작 상자) ----
with left, st.container(border=True, height="stretch", key="sim_control_box"):
    st.markdown(
        '<div class="sim-box-head sim-box-head-blue">'
        '<span class="sim-step-badge">01</span>'
        '<span class="sim-box-title">전략 조건</span>'
        "</div>",
        unsafe_allow_html=True,
    )

    # 현재 선택된 프리셋 상태를 3개 줄에 동기화
    cur_preset = st.session_state.get("sim_preset")
    st.session_state["sim_preset_r1"] = cur_preset if cur_preset in ROW1 else None
    st.session_state["sim_preset_r2"] = cur_preset if cur_preset in ROW2 else None
    st.session_state["sim_preset_r3"] = cur_preset if cur_preset in ROW3 else None

    with st.container(key="sim_preset_group"):
        if ROW1:
            st.segmented_control(
                "프리셋", ROW1, key="sim_preset_r1", on_change=_on_preset_pick, args=("sim_preset_r1",)
            )
        if ROW2:
            st.segmented_control(
                "프리셋 2줄",
                ROW2,
                key="sim_preset_r2",
                label_visibility="collapsed",
                on_change=_on_preset_pick,
                args=("sim_preset_r2",),
            )
        if ROW3:
            st.segmented_control(
                "프리셋 3줄",
                ROW3,
                key="sim_preset_r3",
                label_visibility="collapsed",
                on_change=_on_preset_pick,
                args=("sim_preset_r3",),
            )

    if st.session_state.get("sim_preset") in PRESETS:
        p = PRESETS[st.session_state.sim_preset]
        st.caption(f"**{p.group or '기준'}** — {p.desc}")

    st.markdown('<div class="sim-sec-title">위험가중자산 감축 (억원)</div>', unsafe_allow_html=True)
    st.slider(
        "부동산담보대출",
        0.0,
        3000.0,
        step=0.01,
        key="sim_cut4",
        format="%.0f",
        help=f"현재 잔액 {ui.eok(B['re_loan'])} · 가중치 100%",
    )
    st.slider(
        "기타 유가증권 · 유형자산",
        0.0,
        1000.0,
        step=0.01,
        key="sim_cut6",
        format="%.0f",
        help=f"현재 잔액 {ui.eok(B['other_sec'])} · 가중치 100%",
    )

    st.markdown('<div class="sim-sec-title">배당 · 내부유보</div>', unsafe_allow_html=True)
    st.slider(
        "연간 현금배당 (억원)",
        0.0,
        100.0,
        step=0.01,
        key="sim_div",
        format="%.1f",
        help=f"기준(2025 사업연도) {B['dividend_ref'] / E:.1f}억 · 2024 사업연도 {DIV1 / E:.1f}억",
    )
    st.select_slider(
        "평상시 누적 기간 (년)",
        options=[0, 1, 2, 3],
        key="sim_years",
        help=f"연간 내부유보 = 가정 순이익 {model.AVG_NI / E:,.1f}억(2023~25 평균) − 배당",
    )
    st.caption(f"기준 배당 {B['dividend_ref'] / E:.1f}억 대비 줄인 배당은 2025 결산분부터 자기자본에 바로 유보됩니다.")

vals = {f: st.session_state[k] for f, k in FIELDS.items()}
for f in MONEY:
    vals[f] = vals[f] * E
match = next(
    (
        n
        for n, p in PRESETS.items()
        if all(abs(getattr(p, f) - vals[f]) < 1 for f in MONEY) and p.years == vals["years"]
    ),
    None,
)
strategy = model.Strategy(name=match or "사용자 설정", **vals)
st.session_state["strategy"] = strategy.to_dict()

base_n = model.normal_bis(PRESETS["현상 유지"])
res = model.normal_bis(strategy)

# ---- 02 · 결과 ----
with right, st.container(border=True, height="stretch", key="sim_result_box"):
    st.markdown(
        '<div class="sim-box-head sim-box-head-gray">'
        '<span class="sim-step-badge">02</span>'
        '<span class="sim-box-title">결과</span>'
        "</div>",
        unsafe_allow_html=True,
    )
    a, b = st.columns(2, gap="small")
    a.metric(
        "목표 BIS 비율 (평상시)",
        f"{res['bis']:.2f}%",
        f"{res['bis'] - base_n['bis']:+.2f}%p vs 현재",
        border=True,
        height="stretch",
    )
    b.metric(
        "위험가중자산",
        ui.eok(res["rwa"]),
        ui.eok(-strategy.rwa_cut, sign=True),
        delta_color="inverse",
        border=True,
        height="stretch",
    )

    c, d = st.columns(2, gap="small")
    c.metric(
        "자기자본",
        ui.eok(res["capital"]),
        f"{ui.eok(res['retain'], sign=True)} 내부유보",
        border=True,
        height="stretch",
    )
    d.metric(
        "부동산담보대출 RWA 감축률",
        f"{strategy.cut4 / B['re_loan'] * 100:.1f}%",
        f"잔액 {ui.eok(B['re_loan'])} 기준",
        delta_color="off",
        border=True,
        height="stretch",
    )

    st.markdown('<div style="margin-top: 12px;"></div>', unsafe_allow_html=True)
    st.page_link("views/stress.py", label="이 전략을 위기 상황에 적용해보기 →", icon="⚡")

# ---- 결론 (지금 설정한 전략에 맞춰 자동 작성 — 페이지 질문에 대한 답) ----
ui.conclusion(headline.simulator(strategy, res, base_n))

# ---- 목표 BIS 역산 (솔루션 1 방식) ----
with st.container(border=True, key="sim_inverse_box"):
    st.subheader("목표 BIS 비율 역산")
    st.caption(
        "목표 BIS 비율과 배당을 정하면 필요한 위험가중자산 감축액을 계산하고, "
        "부동산담보대출 : 기타 유가증권·유형자산 잔액 비율로 배분합니다 (솔루션 1 방식)."
    )
    c1, c2, c3 = st.columns([1, 1, 2.2], vertical_alignment="top")
    default_tgt = round(data.value("BIS비율", model.SOL1_TARGETS["강화"]), 2)
    tgt = c1.number_input("목표 BIS 비율 (%)", 20.0, 35.0, default_tgt, step=0.01, key="sim_inv_tgt")
    div = c2.number_input("연간 배당 (억원)", 0.0, 100.0, round(DIV1 / E, 2), step=0.01, key="sim_inv_div")
    inv = model.inverse_target(tgt, div * E)
    with c3:
        st.markdown(
            f'<div class="inv-result-card">'
            f"필요 RWA 감축 <b>{ui.eok(inv['cut'])}</b> → 부동산담보대출 <b>{ui.eok(inv['cut4'])}</b> "
            f"+ 기타 유가증권·유형자산 <b>{ui.eok(inv['cut6'])}</b><br>"
            f"<span style='color:#64748B;font-size:0.9rem;'>"
            f"(조정 자기자본 {ui.eok(inv['capital'])} ÷ 목표 RWA {ui.eok(inv['rwa'])})</span>"
            f"</div>",
            unsafe_allow_html=True,
        )

        def _apply_inverse() -> None:
            cur_years = st.session_state.get("sim_years", 3)
            _to_widget(model.Strategy(cut4=inv["cut4"], cut6=inv["cut6"], dividend=div * E, years=cur_years).to_dict())
            st.session_state["sim_preset"] = None

        st.button("이 조건을 시뮬레이터에 적용", on_click=_apply_inverse, disabled=inv["cut"] < 0)

# ---- 프리셋 비교 ----
with st.expander("전략 프리셋 한눈에 비교"):
    rows = []
    for n, p in PRESETS.items():
        rows.append(
            {
                "전략": n,
                "구분": p.group or "기준",
                "RWA 감축(억원)": p.rwa_cut / E,
                "연간 배당(억원)": p.dividend / E,
                "목표 BIS 비율": model.normal_bis(p)["bis"],
            }
        )
    df = pd.DataFrame(rows)
    fmt = {c: "{:,.2f}" for c in df.columns if df[c].dtype.kind == "f"} | {"RWA 감축(억원)": "{:,.0f}"}
    st.dataframe(df.style.format(fmt), hide_index=True, width="stretch")

ui.source("출처: 전략 시뮬레이터 (DART · FISIS)")
