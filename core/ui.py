
"""공통 화면 요소 — 페이지 헤더 · 결론 · 인사이트 상자, 사이드바, 차트 공통 레이아웃, HTML 차트.

규칙
- 추가 CSS는 이 파일 한 곳에만 작성한다. 페이지 파일에서 CSS를 직접 쓰지 않는다.
- 색 · 배경 등 테마는 .streamlit/config.toml에서 정한다.
- 차트는 Plotly로 그린다.
"""

from __future__ import annotations

import base64
import html
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import chatbot, data


# 색상 체계 — 회사 / 비교 기준 / 증가·감소 / 전략 적용
C_COMPANY = "#2563EB"
C_BENCH = "#94A3B8"
C_UP = "#16A34A"
C_DOWN = "#DC2626"
C_AFTER = "#0D9488"
C_SCENARIO = {"레고랜드 사태": "#DC2626", "저축은행 사태": "#F59E0B"}
E = 100.0  # 백만원 → 억원
FONT = dict(family="Pretendard, 'Noto Sans KR', sans-serif", size=12, color="#334155")
CHART = {"width": "stretch", "config": {"displayModeBar": False}}


CSS = """
<style>
.block-container {padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1680px;}
.stApp:has([data-testid="stSidebar"][data-collapsed="true"]) .block-container {padding-top: 4.2rem;}
h1 {font-size: 1.5rem !important; font-weight: 700 !important; padding: .6rem 0 .3rem 0 !important;}
h3 {font-size: 1.1rem !important;}
.page-sub {color:#64748B; font-size:.88rem; margin-top:-.2rem; margin-bottom:.6rem;}
.page-pill-row {margin:.5rem 0 .9rem 0;}
.page-pill {display:inline-block; font-size:.88rem; font-weight:500; color:#1E3A8A; background:#EFF6FF;
            border-radius:999px; padding:5px 14px;}
.page-qa {border-left:4px solid #2563EB; background:#F8FAFC; padding:10px 14px; border-radius:6px;
          margin:-1.4rem 0 1.2rem 0;}
.page-q {display:block; color:#2563EB; font-size:.82rem; font-weight:700; margin-bottom:3px;}
.page-a {display:block; color:#0F172A; font-size:1.02rem; line-height:1.55;}
.page-a b {color:#0F172A;}
.insight {background:#FFFFFF; padding:12px 14px; border-radius:8px; font-size:.9rem; line-height:1.65;
          color:#1E293B; margin:.2rem 0 .4rem 0;}
.insight b {color:#1E293B;}
.card-title {font-size:1.05rem; font-weight:700; color:#1E293B; margin:0;}
.card-sub {font-size:.78rem; color:#64748B; line-height:1.5; margin:.15rem 0 .2rem 0;}
.wf {display:grid; gap:10px;}
.wf-col {display:flex; flex-direction:column; align-items:center;}
.wf-area {height:250px; display:flex; flex-direction:column; align-items:center; justify-content:flex-end;
         box-sizing:border-box;}
.wf-val {font-size:14px; font-weight:700; color:#31333F; margin-bottom:4px;}
.wf-val.total {font-size:16px;}
.wf-bar {width:110px; max-width:90%; border-radius:4px;}
.wf-name {border-top:2px solid #334155; width:100%; padding-top:8px; text-align:center; font-size:13px; color:#475569;}
.wf-name.total {font-weight:700; color:#0F172A;}
.wf-core {background:#93C5FD;} .wf-sga {background:#94A3B8;} .wf-pre {background:#2563EB;}
.wf-credit {background:#EA580C;} .wf-refund {background:#93C5FD;} .wf-roa {background:#DC2626;}
.wf-val.credit {color:#C2410C;} .wf-val.roa {color:#DC2626;}
.pd {display:grid; gap:24px; border-top:2px solid #334155; margin-top:4px;}
.pd-col {display:flex; flex-direction:column; align-items:center;}
.pd-bar-area {height:210px; display:flex; flex-direction:column; align-items:center;}
.pd-bar {width:96px; border-radius:0 0 6px 6px; background:#94A3B8;}
.pd-bar.now {background:#DC2626;}
.pd-zero {width:96px; height:3px; background:#CBD5E1;}
.pd-val {font-size:16px; font-weight:700; color:#475569; margin-top:6px;}
.pd-val.now {font-size:20px; color:#DC2626;}
.pd-none {font-size:12px; color:#64748B;}
.pd-foot {display:flex; flex-direction:column; align-items:center; gap:4px; padding-top:10px;
          border-top:1px solid #E2E8F0; width:100%; text-align:center;}
.pd-q {font-size:14px; font-weight:700; color:#475569;}
.pd-q.now {color:#0F172A;}
.pd-sub {font-size:12.5px; color:#475569;}
.pd-sub b.now {color:#DC2626;}
.hm-wrap {overflow-x:auto;}
.hm {display:grid; gap:3px; align-items:center; min-width:860px;}
.hm-h {display:flex; flex-direction:column; align-items:center; gap:1px; padding:4px 0; border-radius:4px;
       border:1px solid transparent;}
.hm-h b {font-size:13px; font-weight:700; color:#31333F;}
.hm-h span {font-size:10.5px; color:#64748B;}
.hm-h.down {background:#FFF7ED; border-color:#FDBA74;}
.hm-h.down b {color:#C2410C;}
.hm-lab {height:34px; display:flex; align-items:center; font-size:13px; color:#31333F; padding-left:10px;}
.hm-lab.total {font-weight:700; color:#0F172A; padding-left:0;}
.hm-d {height:34px; border-radius:4px; border:1px solid #CBD5E1; display:flex; align-items:center;
       justify-content:center; font-size:12.5px; font-weight:700;}
.hm-d.neg {color:#C2410C;} .hm-d.pos {color:#1D4ED8;}
.hm-g {grid-column:1 / -1; font-size:12px; font-weight:700; color:#64748B; padding-top:6px;}
.hm-c {height:34px; border-radius:4px; display:flex; align-items:center; justify-content:center; font-size:12.5px;}
.hm-c.zero {background:#F8FAFC; color:#94A3B8; font-size:12px;}
.hm-legend {display:flex; align-items:center; gap:16px; flex-wrap:wrap; font-size:12.5px; color:#475569;
            margin:2px 0 8px 0;}
.hm-legend span {display:inline-flex; align-items:center; gap:6px;}
.hm-legend i {display:inline-block; width:14px; height:14px; border-radius:3px;}
.hm-legend i.down {background:#FFF7ED; border:1px solid #FDBA74; box-sizing:border-box;}
.hm-legend b.down {color:#C2410C;}
.legend-row {font-size:.78rem; color:#475569; display:flex; align-items:center; gap:6px; flex-wrap:wrap;}
.sig-area {font-size:.75rem; font-weight:700; color:#475569; letter-spacing:.02em;}
.sig-title {font-size:1.02rem; font-weight:700; line-height:1.4; color:#1E293B; margin:.2rem 0 .4rem 0;}
.sig-big {font-size:1.85rem; font-weight:700; color:#1E293B; letter-spacing:-.02em; line-height:1.2;}
.sig-sub {font-size:.75rem; color:#475569; line-height:1.5;}
.intro {display:flex; gap:20px; align-items:center; margin:1.6rem 0 2.6rem 0;}
.intro img {width:84px; height:auto; border-radius:6px; flex-shrink:0;}
.intro-body {display:flex; flex-direction:column; gap:8px; min-width:0;}
.intro-head {display:flex; align-items:center; gap:8px; flex-wrap:wrap;}
.intro-name {font-size:1.2rem; font-weight:700; color:#1E293B;}
.intro-tag {font-size:.75rem; color:#1E3A8A; background:#EFF6FF; border-radius:12px; padding:2px 10px;}
.intro p {margin:0; font-size:.9rem; line-height:1.6; color:#334155;}
.panel-title {font-size:1.12rem; font-weight:700; color:#1E293B; margin:.1rem 0 .3rem 0;}
.low-box {background:#F8FAFC; border-radius:8px; padding:10px 12px; display:flex; flex-direction:column; gap:2px;}
.low-box .lb-name {font-size:.75rem; color:#475569;}
.low-box .lb-val {font-size:1.6rem; font-weight:700; line-height:1.25;}
.low-box .lb-sub {font-size:.75rem; color:#475569;}
.big-row {display:flex; align-items:baseline; gap:12px; flex-wrap:wrap;}
.big-row .big {font-size:1.85rem; font-weight:700; color:#C2410C;}
.big-row .big-sub {font-size:.8rem; color:#475569;}
.muted {font-size:.75rem; color:#64748B;}
.strat {display:grid; grid-template-columns:minmax(0,1.5fr) minmax(0,1fr) minmax(0,1fr); gap:10px; align-items:center;}
.strat.head {font-size:.72rem; color:#64748B; line-height:1.45;}
.strat.row {padding:10px 0; border-top:1px solid #E2E8F0;}
.strat .s-sol {font-size:.72rem; color:#64748B;} .strat .s-name {font-size:.92rem; font-weight:700;}
.strat .s-how {font-size:.72rem; color:#475569;}
.strat .s-val {font-size:1.25rem; font-weight:700; color:#1E293B; line-height:1.3;}
.strat .s-d {font-size:.72rem; color:#15803D;}
.conclusion {background:#EAF7F0; border-radius:10px; padding:16px 20px; margin:.6rem 0 1.4rem 0;}
.conclusion p {margin:0; font-size:1.02rem; line-height:1.6; color:#1E293B;}
.conclusion p.kis {font-size:.82rem; color:#475569; margin-top:.5rem;}
[class*="st-key-sigl"] {border-top:1px solid #F1F5F9; padding-top:.5rem; margin-top:auto; gap:.5rem !important;}
.sig-more {font-size:.75rem; color:#94A3B8;}
[class*="st-key-sigl"] [data-testid="stPageLink"] a {padding:0;}
[class*="st-key-sigl"] [data-testid="stPageLink"] p {font-size:.8rem; font-weight:500; color:#2563EB;}
.src {color:#94A3B8; font-size:.75rem; margin-top:-.4rem;}
div[data-testid="stMetric"] {background:#FFFFFF;}
[data-testid="stMetricLabel"] strong {font-size:1.15em; font-weight:700; color:#1E293B;}

/* 챗봇 질문으로 이동한 차트 카드 강조 */
.st-key-chart_card_fin_roa,
.st-key-chart_card_fin_nim,
.st-key-chart_card_fin_npl,
.st-key-chart_card_fin_bis {
    transition: outline 0.2s ease, box-shadow 0.2s ease;
}
</style>
"""


LOGO = Path(__file__).resolve().parent.parent / "assets" / "logo.png"


# 사이드바 — 은행 이름 · 메뉴 · 금융용어 챗봇 카드
SIDEBAR_CSS = """
<style>
[data-testid="stSidebarHeader"] {position:absolute; top:0; right:0; z-index:2;}
[data-testid="stSidebarUserContent"] {padding-top:1.6rem; padding-bottom:1.2rem;}
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] {min-height:calc(100vh - 2.8rem);}
.brand {display:flex; align-items:center; gap:.65rem; margin-bottom:2.1rem;}
.brand-name {font-size:1.35rem; font-weight:700; letter-spacing:-.01em; color:#FFFFFF;
              background:linear-gradient(90deg, #60A5FA 0%, #34D399 100%); -webkit-background-clip:text;
              background-clip:text; -webkit-text-fill-color:transparent;}
.nav-group {color:#8DA2BF; font-size:.75rem; margin:.9rem 0 .35rem .55rem;}
[data-testid="stLayoutWrapper"]:has(> .st-key-chatbot) {margin-top:auto;}

.st-key-chatbot {
    background: linear-gradient(135deg, #17468A 0%, #11566B 52%, #116158 100%);
    border: 1px solid rgba(96, 165, 250, 0.38);
    border-radius: 16px;
    padding: 15px 15px 13px 15px;
    gap: .55rem;
    box-shadow: 0 8px 22px rgba(5, 15, 30, 0.34), inset 0 1px 0 rgba(167, 243, 208, 0.22);
}
.chat-head {display:flex; align-items:center; gap:.5rem; color:#FFFFFF; font-size:.93rem; font-weight:700;
             white-space:nowrap; padding-bottom:.5rem;}
.chat-badge {font-size:.67rem; font-weight:600; color:#A7F3D0; background:rgba(16, 185, 129, 0.16);
             border:1px solid rgba(52, 211, 153, 0.35); border-radius:999px;
             padding:1px .52rem; white-space:nowrap; line-height:1.4;}
.chat-desc {font-size:.81rem; line-height:1.58; color:#E2E8F0; padding-top:.1rem; margin-bottom:1.05rem;}

.chat-head svg {
    width: 16px; height: 16px; flex-shrink: 0; stroke: #FFFFFF;
    background: linear-gradient(135deg, #3B82F6 0%, #10B981 100%);
    padding: 5px; border-radius: 8px; box-sizing: content-box;
    box-shadow: 0 2px 6px rgba(16, 185, 129, 0.28);
}

.st-key-chatbot [data-testid="stWidgetLabel"] p {font-size:.74rem !important; font-weight:600 !important; color:#A7F3D0 !important;}
.st-key-chatbot button[kind="pills"],
.st-key-chatbot [data-baseweb="tag"] {
    background-color: rgba(255, 255, 255, 0.08) !important;
    border: 1px solid rgba(167, 243, 208, 0.28) !important;
    color: #F0FDF4 !important;
    font-size: .76rem !important;
    border-radius: 999px !important;
}
.st-key-chatbot button[kind="pills"]:hover {
    background: linear-gradient(90deg, rgba(59, 130, 246, 0.35) 0%, rgba(16, 185, 129, 0.35) 100%) !important;
    border-color: rgba(110, 231, 183, 0.65) !important;
    color: #FFFFFF !important;
}

.st-key-chatbot [data-testid="stChatInput"] > div {
    background: rgba(9, 24, 44, 0.72);
    border: 1px solid rgba(110, 231, 183, 0.34);
    border-radius: 10px;
}
.st-key-chatbot [data-testid="stChatInput"] > div:focus-within {
    border-color: #34D399;
    box-shadow: 0 0 0 2px rgba(52, 211, 153, 0.2);
}
.st-key-chatbot [data-testid="stChatInput"] textarea {height:auto !important; field-sizing:content; max-height:6.5rem;
                                                      width:100% !important; font-size:.82rem !important;}
.st-key-chatbot [data-testid="stChatInput"] > div > div > div:first-child > * {flex:1 1 auto; min-width:0;}
.st-key-chatbot [data-testid="stChatInput"] > div > div > div:last-child {flex:0 0 auto !important; width:auto !important;}
.st-key-chatbot [data-testid="stChatInput"] > div > div {flex-direction:row !important; align-items:flex-end !important;}
.st-key-chatbot [data-testid="stChatInput"] > div > div > div:first-child {flex:1 1 auto; min-width:0;}

.msg {font-size:.81rem; line-height:1.6; padding:.52rem .75rem; margin-bottom:.55rem; max-width:92%;}
.msg-user {background:linear-gradient(135deg, #2563EB 0%, #0D9488 100%);
           border:1px solid rgba(167, 243, 208, 0.32); color:#FFFFFF;
           border-radius:12px 12px 2px 12px; margin-left:auto; width:fit-content;}
.msg-bot {background:rgba(9, 24, 44, 0.78); border:1px solid rgba(148, 163, 184, 0.22); color:#E2E8F0;
          border-radius:12px 12px 12px 2px;}
.msg-bot b {color:#FFFFFF;}
.chat-note {font-size:.69rem; color:#A7F3D0; opacity:0.8;}
</style>
"""


CHAT_ICON = (
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg>'
)


@st.cache_data
def _logo_b64() -> str:
    return base64.b64encode(LOGO.read_bytes()).decode()


def sidebar_brand() -> None:
    """사이드바 맨 위 — 푸른저축은행 이름."""
    st.markdown(SIDEBAR_CSS, unsafe_allow_html=True)
    st.markdown(
        f'<div class="brand"><span class="brand-name">{data.COMPANY}</span></div>',
        unsafe_allow_html=True,
    )


def sidebar_nav(pages: dict[str, list]) -> None:
    """메뉴 — app.py의 PAGES 그룹 순서대로 표시."""
    for group, items in pages.items():
        if group:
            st.markdown(f'<div class="nav-group">{group}</div>', unsafe_allow_html=True)
        for p in items:
            st.page_link(p)


# ---- 금융용어 챗봇 카드 ----

def _ask(question: str, page: str) -> None:
    question = question.strip()
    if not question:
        return

    a = chatbot.answer(question, page)

    msgs = st.session_state.setdefault("chat_msgs", [])
    msgs.append(dict(role="user", text=question))
    msgs.append(
        dict(
            role="bot",
            text=a.text,
            pages=a.pages,
            related=a.related,
            chart_id=a.chart_id,
        )
    )
    st.session_state["chat_open"] = True

    # 그래프 조회 질문이면 해당 영역을 선택하고 재무 지표 페이지로 이동
    chart_tabs = {
        "fin_roa": "수익성",
        "fin_nim": "수익성",
        "fin_liq": "유동성",
        "fin_ldr": "유동성",
        "fin_reloan": "자산건전성",
        "fin_secured": "자산건전성",
        "fin_npl": "자산건전성",
        "fin_loss": "자산건전성",
        "fin_bis": "자본적정성",
    }

    if a.chart_id in chart_tabs:
        st.session_state["financials_selected_tab"] = chart_tabs[a.chart_id]
        st.session_state["highlight_chart_id"] = a.chart_id

        if page != "재무 지표":
            st.switch_page("views/financials.py")


def _on_chip(page: str) -> None:
    term = st.session_state.get("chat_chip")
    if term:
        _ask(term, page)
    st.session_state["chat_chip"] = None


def _on_submit(page: str) -> None:
    _ask(st.session_state.get("chat_q") or "", page)


def _set_open(value: bool) -> None:
    st.session_state["chat_open"] = value


def _new_chat() -> None:
    """새 대화 — 대화 내용을 비우고 카드도 접는다."""
    st.session_state["chat_msgs"] = []
    st.session_state["chat_open"] = False


def _bubble(m: dict) -> str:
    text = html.escape(m["text"])

    if m["role"] == "user":
        return f'<div class="msg msg-user">{text}</div>'

    body = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return f'<div class="msg msg-bot">{body}</div>'


def sidebar_chatbot(page: str, pages: dict[str, list]) -> None:
    """사이드바 맨 아래 금융용어 챗봇 카드."""
    msgs: list[dict] = st.session_state.get("chat_msgs", [])
    is_open = st.session_state.get("chat_open", False) and bool(msgs)
    by_title = {p.title: p for items in pages.values() for p in items}

    with st.container(key="chatbot"):
        head, b1, b2 = st.columns([7, 1, 1], vertical_alignment="center", gap="small")

        badge = "" if chatbot.CONNECTED else '<span class="chat-badge">준비 중</span>'
        head.markdown(
            f'<div class="chat-head">{CHAT_ICON}<span>금융용어 챗봇</span>{badge}</div>',
            unsafe_allow_html=True,
        )

        if is_open:
            b1.button(
                "",
                icon=":material/refresh:",
                key="chat_new",
                help="새 대화",
                type="tertiary",
                on_click=_new_chat,
                disabled=not msgs,
            )
            b2.button(
                "",
                icon=":material/expand_more:",
                key="chat_close",
                help="접기",
                type="tertiary",
                on_click=_set_open,
                args=(False,),
            )
        elif msgs:
            b2.button(
                "",
                icon=":material/expand_less:",
                key="chat_expand",
                help="대화 펼치기",
                type="tertiary",
                on_click=_set_open,
                args=(True,),
            )

        terms = data.PAGE_TERMS.get(page, [])

        if is_open:
            with st.container(height=380, border=False):
                if not msgs:
                    st.markdown(
                        '<div class="chat-desc">모르는 용어를 입력하거나 아래에서 골라 보십시오.</div>',
                        unsafe_allow_html=True,
                    )

                for m in msgs:
                    st.markdown(_bubble(m), unsafe_allow_html=True)

                    for title in m.get("pages", []):
                        if title in by_title:
                            st.page_link(by_title[title], label=f"{title}에서 보기")

            last = msgs[-1] if msgs else {}
            asked = {m["text"] for m in msgs if m["role"] == "user"}
            options = last.get("related") or [t for t in terms if t not in asked] or terms
            label = "이어서 물어보기" if msgs else "이 화면의 용어"

        else:
            st.markdown(
                '<div class="chat-desc">대시보드를 보다가 모르는 용어가 있으면 바로 물어보십시오.</div>',
                unsafe_allow_html=True,
            )
            options, label = terms, "이 화면의 용어"

        if options:
            st.pills(label, options, key="chat_chip", on_change=_on_chip, args=(page,))

        st.chat_input(
            "예: 예대율이 뭐야?",
            key="chat_q",
            on_submit=_on_submit,
            args=(page,),
        )

        if is_open:
            st.markdown(
                '<div class="chat-note">답변은 학습용 설명이며 투자 조언이 아닙니다.</div>',
                unsafe_allow_html=True,
            )


# ---- 공통 화면 요소 ----

def page_header(title: str, subtitle: str = "", question: str = "") -> None:
    """페이지 제목 — 제목 아래 질문 타원, 그 아래 부제."""

    st.markdown(CSS, unsafe_allow_html=True)

    highlight_id = st.session_state.get("highlight_chart_id")

    if highlight_id in {"fin_roa", "fin_nim", "fin_liq", "fin_ldr", "fin_reloan",
                        "fin_secured", "fin_npl", "fin_loss", "fin_bis",}:
        st.markdown(
            f"""
            <style>
            .st-key-chart_card_{highlight_id} {{
                outline: 3px solid #2563EB !important;
                outline-offset: 3px;
                box-shadow: 0 0 0 5px rgba(37, 99, 235, 0.12);
                border-radius: 12px;
            }}
            </style>
            """,
            unsafe_allow_html=True,
        )

    st.title(title)

    if question:
        st.markdown(
            f'<div class="page-pill-row"><span class="page-pill">{question}</span></div>',
            unsafe_allow_html=True,
        )

    if subtitle:
        st.markdown(
            f'<div class="page-sub">{subtitle}</div>',
            unsafe_allow_html=True,
        )

def problem_box(question: str, answer: str) -> None:
    """통합 페이지 메인 문제 — 왼쪽 파란 선 상자 안에 질문과 답."""
    st.markdown(
        f'<div class="page-qa"><span class="page-q">{question}</span>'
        f'<span class="page-a">{answer}</span></div>',
        unsafe_allow_html=True,
    )


def conclusion(text: str, note: str = "") -> None:
    """페이지 하단 결론 상자."""
    extra = f'<p class="kis">{note}</p>' if note else ""
    st.markdown(
        f'<div class="conclusion"><p>💡 {text}</p>{extra}</div>',
        unsafe_allow_html=True,
    )


def company_intro(tags: list[str], text: str) -> None:
    """통합 페이지 맨 위 기업 소개."""
    chips = "".join(f'<span class="intro-tag">{t}</span>' for t in tags)

    st.markdown(
        f'<div class="intro"><img src="data:image/png;base64,{_logo_b64()}" alt="{data.COMPANY} 로고">'
        f'<div class="intro-body"><div class="intro-head">'
        f'<span class="intro-name">{data.COMPANY}</span>{chips}</div>'
        f'<p>{text}</p></div></div>',
        unsafe_allow_html=True,
    )


def panel_head(kicker: str, title: str) -> None:
    """통합 페이지 분석 영역 머리."""
    st.markdown(
        f'<div class="sig-area">{kicker}</div><div class="panel-title">{title}</div>',
        unsafe_allow_html=True,
    )


def insight(text: str) -> None:
    """차트 아래 인사이트."""
    st.markdown(f'<div class="insight">{text}</div>', unsafe_allow_html=True)


def card_head(title: str, sub: str = "") -> None:
    """카드 머리 — 지표 이름과 단위 · 읽는 법."""
    sub_html = f'<div class="card-sub">{sub}</div>' if sub else ""
    st.markdown(
        f'<div class="card-title">{title}</div>{sub_html}',
        unsafe_allow_html=True,
    )


def source(text: str) -> None:
    """페이지 맨 아래 출처."""
    st.markdown(f'<div class="src">{text}</div>', unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# 표시 형식
# ----------------------------------------------------------------------------

def eok(v: float, sign: bool = False) -> str:
    """백만원 → 억원."""
    return f"{v / E:+,.0f}억원" if sign else f"{v / E:,.0f}억원"


def pct(v: float) -> str:
    return f"{v:,.1f}%" if abs(v) >= 50 else f"{v:,.2f}%"


# ----------------------------------------------------------------------------
# 차트
# ----------------------------------------------------------------------------

def layout(fig: go.Figure, height: int = 300, legend: bool = True) -> go.Figure:
    """차트 공통 레이아웃."""
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=FONT,
        legend=(
            dict(
                orientation="h",
                yanchor="bottom",
                y=1.0,
                xanchor="right",
                x=1,
                font=dict(size=11),
            )
            if legend
            else None
        ),
        showlegend=legend,
        hovermode="x unified",
    )

    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1", tickfont=dict(size=10))

    # 분기 라벨이 숫자로 해석되지 않도록 x가 문자열인 차트만 범주형 축으로 설정
    if any(t.x is not None and len(t.x) and isinstance(t.x[0], str) for t in fig.data):
        fig.update_xaxes(type="category")

    fig.update_yaxes(gridcolor="#EEF2F7", zeroline=False, tickfont=dict(size=10))
    return fig


def waterfall(
    labels: list[str],
    values: list[float],
    start_label: str,
    start: float,
    end_label: str,
    height: int = 360,
) -> go.Figure:
    """기여도 워터폴 — 시작 값 → 항목별 증감 → 끝 값."""
    fig = go.Figure(
        go.Waterfall(
            x=[start_label, *labels, end_label],
            measure=["absolute", *["relative"] * len(labels), "total"],
            y=[start, *values, 0],
            text=[
                f"{start:.2f}",
                *[f"{v:+.2f}" for v in values],
                f"{start + sum(values):.2f}",
            ],
            textposition="outside",
            increasing=dict(marker=dict(color=C_UP)),
            decreasing=dict(marker=dict(color=C_DOWN)),
            totals=dict(marker=dict(color=C_COMPANY)),
            connector=dict(line=dict(color="#CBD5E1", width=1)),
            hovertemplate="%{x}: %{text}<extra></extra>",
        )
    )

    path = np.cumsum([start, *values])
    lo, hi = path.min(), path.max()
    pad = (hi - lo) * 0.35 + 0.05

    if lo > 0:
        fig.update_yaxes(range=[max(lo - pad, 0), hi + pad])
    else:
        fig.update_yaxes(range=[min(lo - pad, 0), max(hi + pad, 0)])

    return layout(fig, height, legend=False)


# ---- 원인 분석: 반기별 기여 패턴 히트맵 ----

HEAT_DOWN, HEAT_UP = "234, 88, 12", "37, 99, 235"


def _heat_cell(v: float, lim: float) -> str:
    if pd.isna(v) or abs(v) < 0.005:
        return '<div class="hm-c zero">0</div>'

    a = min(abs(v) / lim, 1) * 0.85 + 0.08
    fg = "#FFFFFF" if a > 0.55 else "#1E293B"

    return (
        f'<div class="hm-c" style="background:rgba({HEAT_UP if v > 0 else HEAT_DOWN},{a:.2f});'
        f'color:{fg}">{v:+.2f}</div>'
    )


def _half_short(label: str) -> str:
    """'21년 하반기' → '21하'."""
    m = re.match(r"(\d{2})년\s*([상하])", label)
    return f"{m.group(1)}{m.group(2)}" if m else label


def contrib_heatmap(
    rows: pd.DataFrame,
    groups: list[tuple[str, list[str]]],
    label: dict[str, str],
) -> str:
    """반기별 BIS 비율 기여도 히트맵 (HTML)."""
    lim = 1.6
    n = len(rows)
    g = ["<div></div>"]

    for _, r in rows.iterrows():
        down = " down" if r.dbis < 0 else ""
        g.append(
            f'<div class="hm-h{down}"><b>{_half_short(r.period_label)}'
            f'{" ▼" if down else ""}</b>'
            f'<span>{r.period_start[2:]}→{r.period_end[2:]}</span></div>'
        )

    g.append('<div class="hm-lab total">BIS 비율 변동</div>')

    for d in rows.dbis:
        g.append(f'<div class="hm-d {"neg" if d < 0 else "pos"}">{d:+.2f}</div>')

    for name, cs in groups:
        g.append(f'<div class="hm-g">{name}</div>')

        for c in cs:
            g.append(f'<div class="hm-lab">{label[c]}</div>')
            g.extend(_heat_cell(v, lim) for v in rows[c])

    cols = f"grid-template-columns:200px repeat({n}, minmax(64px, 1fr))"
    return f'<div class="hm-wrap"><div class="hm" style="{cols}">{"".join(g)}</div></div>'


def heatmap_legend() -> str:
    """히트맵 범례."""
    return (
        f'<div class="hm-legend"><span><i style="background:rgba({HEAT_DOWN},0.85)"></i>'
        f'BIS 비율을 낮춘 기여</span>'
        f'<span><i style="background:rgba({HEAT_UP},0.85)"></i>BIS 비율을 높인 기여</span>'
        '<span><i class="down"></i><b class="down">▼</b> BIS 비율이 하락한 반기</span></div>'
    )


# ---- 위기상황분석: 기준 시점별 BIS 하락폭 ----

def past_drop_bars(df: pd.DataFrame) -> str:
    """같은 충격에서 기준 시점별 BIS 비율 하락폭."""
    scale = 170 / max(float(-df["drop"].min()), 0.5)
    cols = []

    for _, r in df.iterrows():
        now = " now" if r.now else ""
        drop = float(r["drop"])

        if drop < -0.005:
            bar = (
                f'<div class="pd-bar{now}" style="height:{round(-drop * scale)}px"></div>'
                f'<span class="pd-val{now}">{drop:+.2f}%p</span>'
            )
            low = f"출발 {r.start:.2f}% → 최저 {r.low:.2f}%"
        else:
            bar = (
                '<div class="pd-zero"></div><span class="pd-val">0</span>'
                '<span class="pd-none">하락 없음</span>'
            )
            low = f"출발 {r.start:.2f}% · 출발 아래로 안 내려감"

        cols.append(
            f'<div class="pd-col"><div class="pd-bar-area">{bar}</div><div class="pd-foot">'
            f'<span class="pd-q{now}">{r.quarter}{" · 지금" if r.now else ""}</span>'
            f'<span class="pd-sub">{low}</span>'
            f'<span class="pd-sub">충격 전 반기 세전 ROA '
            f'<b class="{now.strip()}">{r.roa:.2f}%</b></span></div></div>'
        )

    return (
        f'<div class="pd" style="grid-template-columns:repeat({len(df)}, minmax(0, 1fr))">'
        f'{"".join(cols)}</div>'
    )


# ---- 재무 지표: 단계별 막대 ----

def step_bars(
    steps: list[tuple[str, float, float, str, str, bool]],
    height: int = 210,
) -> str:
    """단계별 막대 — steps: (이름, 시작 값, 끝 값, 표시 글자, 종류, 합계 여부)."""
    vals = [v for _, s, e, *_ in steps for v in (s, e)] + [0.0]
    vmax, vmin = max(vals), min(vals)
    scale = height / max(vmax - vmin, 1e-9)
    cols = []

    for name, s, e, label, kind, total in steps:
        hi, lo = max(s, e), min(s, e)
        pad = round((lo - vmin) * scale)
        h = max(round((hi - lo) * scale), 3)
        tot = " total" if total else ""

        cols.append(
            f'<div class="wf-col"><div class="wf-area" style="padding-bottom:{pad}px">'
            f'<span class="wf-val{tot} {kind}">{label}</span>'
            f'<div class="wf-bar wf-{kind}" style="height:{h}px"></div>'
            f'</div><div class="wf-name{tot}">{name}</div></div>'
        )

    return (
        f'<div class="wf" style="grid-template-columns:repeat({len(steps)}, minmax(0, 1fr))">'
        f'{"".join(cols)}</div>'
    )
