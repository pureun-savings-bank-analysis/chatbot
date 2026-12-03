
import streamlit as st

from src.generator import generate_answer


# =====================================
# 페이지 설정
# =====================================

st.set_page_config(
    page_title="푸른저축은행 기업 분석",
    page_icon="📊",
    layout="wide"
)


# =====================================
# 세션 상태 초기화
# =====================================

if "messages" not in st.session_state:
    st.session_state.messages = []


# =====================================
# 사이드바
# =====================================

with st.sidebar:

    st.title("📊 푸른저축은행")
    st.caption("기업 분석 대시보드")

    st.divider()

    # 금융용어 챗봇 접기 / 펼치기
    with st.expander("💬 금융용어 챗봇", expanded=False):

        st.caption(
            "금융용어에 관해 질문하면 "
            "AI가 참고 문서를 검색하여 답변합니다."
        )

        # 이전 대화 출력
        for message in st.session_state.messages:

            with st.chat_message(message["role"]):
                st.markdown(message["content"])

                if message["role"] == "assistant":

                    sources = message.get("sources", [])

                    if sources:

                        with st.expander("참고 문서"):

                            for source in sources:
                                st.caption(
                                    f"{source['term']} | "
                                    f"{source['source']}"
                                )
                                st.caption(
                                    f"문서 ID: {source['doc_id']}"
                                )

        # 질문 입력
        query = st.chat_input(
            "금융용어를 질문하세요.",
            key="finance_chat_input"
        )

        if query:

            st.session_state.messages.append({
                "role": "user",
                "content": query
            })

            with st.spinner("금융용어 검색 및 답변 생성 중..."):

                try:

                    result = generate_answer(query)

                    answer = result["answer"]
                    sources = result["sources"]

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer,
                        "sources": sources
                    })

                    st.rerun()

                except Exception as e:

                    st.error(
                        "답변 생성 중 오류가 발생했습니다."
                    )

                    st.exception(e)

        if st.button(
            "대화 초기화",
            key="clear_chat",
            use_container_width=True
        ):

            st.session_state.messages = []
            st.rerun()


# =====================================
# 메인 화면
# =====================================

st.title("푸른저축은행 기업 분석")

st.markdown(
    """
    DART 및 FISIS 데이터를 활용한
    푸른저축은행의 재무 및 경영 건전성 분석 대시보드입니다.
    """
)

st.divider()

st.subheader("기업 분석")

st.info(
    "이 영역에 푸른저축은행의 재무 현황, "
    "BIS 자기자본비율, PF 대출 및 건전성 분석을 추가할 예정입니다."
)
