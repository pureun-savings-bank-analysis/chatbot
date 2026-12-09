import os
import re
import streamlit as st
from dotenv import load_dotenv
from google import genai

from chatbot_core.retrieval import retrieve, build_context
from chatbot_core.query_expansion import expand_query


# 환경변수 로드
load_dotenv()


# Gemini API 초기화
def get_gemini_client():
    # 1. 로컬 .env 환경변수 확인
    api_key = os.getenv("GEMINI_API_KEY")

    # 2. Streamlit Cloud Secrets 확인
    if not api_key:
        try:
            api_key = (
                st.secrets.get("GEMINI_API_KEY")
                or st.secrets.get("supabase", {}).get("GEMINI_API_KEY")
            )
        except Exception:
            pass

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY가 환경변수 또는 Streamlit Secrets에 설정되어 있지 않습니다."
        )

    return genai.Client(api_key=api_key)

# Gemini 답변 생성
def generate_answer(query, top_k=5):

    if not isinstance(query, str) or not query.strip():
        return {
            "answer": "질문을 입력해 주세요.",
            "sources": []
        }

    # 1. 하이브리드 검색
    results = retrieve(query, top_k=top_k)

    # 2. 검색 결과가 없는 경우
    if not results:
        return {
            "answer": (
                "질문과 관련된 금융용어 자료를 찾지 못했습니다. "
                "다른 용어로 질문해 주세요."
            ),
            "sources": []
        }

    # 3. 검색 문맥 구성
    context = build_context(results)

    # 4. 질문 정규화
    normalized_query = expand_query(query)

    # 5. Gemini 프롬프트

    prompt = f"""
당신은 금융용어 전문 RAG 챗봇입니다.

다음 규칙을 반드시 지키세요.

1. 답변은 반드시 참고 문서의 내용에 근거해서 작성하세요.
2. 참고 문서에 질문의 용어와 동일한 개념 또는 약어가 포함되어 있으면 해당 문서를 활용하세요.
3. 질문의 표현과 문서의 용어가 다르더라도, 문서에서 두 표현의 관계를 확인할 수 있다면 동일한 개념으로 연결하여 답변하세요.
3-1. 두 개 이상의 금융용어가 같은 의미인지 질문하면 각 용어의 정의를 참고 문서에서 찾아 비교하세요.
3-2. 비율 지표를 비교할 때는 분자, 분모, 산정 대상과 기준을 구분하세요.
3-3. 두 용어가 관련된 개념이라고 해서 무조건 동일한 지표라고 답하지 마세요.
3-4. 참고 문서에서 동일성을 확인할 근거가 부족하다면, 확인 가능한 공통점과 차이점만 설명하고 동일 여부는 단정하지 마세요.
4. 특히 영문 약어(NPL, ROA, ROE, BIS 등)와 한글 금융용어가 문서에서 연결되어 있다면 이를 적극적으로 활용하세요.
5. 참고 문서에 질문한 용어의 정의가 있다면 자료가 부족하다고 답하지 말고 해당 정의를 설명하세요.
6. 문서에 없는 수치, 사실, 원인은 추측하거나 만들어내지 마세요.
7. 여러 문서를 활용하면 실제 설명에 사용한 문서 번호를 [문서 1] 형식으로 표시하세요.
8. 문서 번호는 제공된 참고 문서에 실제 존재하는 번호만 사용하세요.
9. 초보자도 이해할 수 있도록 쉬운 한국어로 설명하세요.
10. 질문과 관련된 내용만 간결하고 정확하게 답변하세요.
11. 정의와 관련 근거가 문서에 없다면 다음과 같이 답하세요.
   "제공된 자료만으로는 정확하게 답변하기 어렵습니다."

[원본 질문]
{query}

[확장 질문]
{normalized_query}

[참고 문서]
{context}

[답변]
"""


    # 6. Gemini API 호출
    client = get_gemini_client()

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    answer = response.text

    # 7. 답변과 출처 반환
    # 7. 답변에서 인용한 문서 번호 추출

    cited_ranks = {
        int(rank)
        for rank in re.findall(r"\[문서\s*(\d+)\]", answer)
    }

    # 8. 인용한 문서에 해당하는 검색 결과만 출처로 반환
    sources = [
        {
            "rank": doc["rank"],
            "doc_id": doc["doc_id"],
            "term": doc["term"],
            "source": doc["source"]
        }
        for doc in results
        if doc["rank"] in cited_ranks
    ]

    return {
        "answer": answer,
        "sources": sources
    }



# 독립 실행 테스트
if __name__ == "__main__":

    queries = [
        "NIM의 뜻이 뭐야?",
        "nim이 뭐야?"
    ]

    for query in queries:

        print("\n" + "=" * 60)
        print("질문:", query)

        result = generate_answer(query)

        print("\n========== Gemini 답변 ==========")
        print(result["answer"])

        print("\n========== 참고 문서 ==========")

        for source in result["sources"]:
            print(
                f'{source["doc_id"]} | '
                f'{source["term"]} | '
                f'{source["source"]}'
            )
