"""푸른저축은행 기업분석 대시보드 — 진입점.

실행:  uv run streamlit run app.py

페이지 추가 방법
1. views/ 에 페이지 파일을 만든다.
2. 아래 PAGES 에 st.Page("views/xxx.py", title="...", icon="...") 형태로 등록한다.
3. 페이지 파일에는 계산식 · 숫자를 직접 쓰지 않고 core/ 의 재료를 import 해서 배치만 한다.
"""

import streamlit as st

from core import data, ui

st.set_page_config(page_title="푸른저축은행 기업분석 대시보드", page_icon="🏦", layout="wide")

# Supabase 연결이 안 되면 페이지를 그리지 않고 안내만 보여 준다
ok, message = data.check_connection()
if not ok:
    st.title("데이터베이스에 연결할 수 없습니다")
    st.error(message)
    st.stop()

# 메뉴 그룹 → 페이지 목록. 빈 문자열 그룹은 그룹 이름 없이 최상단에 표시된다.
PAGES: dict[str, list] = {
    "": [st.Page("views/overview.py", title="통합", icon="🏠", default=True)],
    "현황": [st.Page("views/financials.py", title="재무 지표", icon="📈")],
    "분석 도구": [
        st.Page("views/drivers.py", title="원인 분석", icon="🔍"),
        st.Page("views/stress.py", title="위기상황분석", icon="⚡"),
        st.Page("views/simulator.py", title="전략 시뮬레이터", icon="🎛️"),
    ],
}
pg = st.navigation(PAGES, position="hidden")  # 메뉴는 사이드바에 직접 그린다 (ui.sidebar_nav)

# ---- 사이드바: 위에서부터 은행 이름 · 메뉴 · 금융용어 챗봇 ----
with st.sidebar:
    ui.sidebar_brand()
    ui.sidebar_nav(PAGES)
    ui.sidebar_chatbot(pg.title, PAGES)

pg.run()
