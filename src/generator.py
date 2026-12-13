
import os
import re
from dotenv import load_dotenv
from google import genai

from src.retrieval import retrieve, build_context
from src.query_expansion import expand_query


# 환경변수 로드
load_dotenv()


# Gemini API 초기화
def get_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY가 .env 파일에 설정되어 있지 않습니다."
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

1. 답변은 반드시 제공된 참고 문서의 내용만을 근거로 작성하세요.
   참고 문서에 없는 사실이나 수치를 추론하여 단정하지 마세요.
2. 참고 문서에 없는 사실이나 수치를 임의로 만들어 내지 마세요.
3. 원본 질문과 정규화된 질문은 같은 질문입니다.
   대소문자 차이만으로 질문의 의미를 다르게 해석하지 마세요.
4. 정규화된 질문에 금융용어 또는 약어의 대응 관계가 포함되어 있다면
   이를 질문의 의미를 파악하는 데 활용하세요.
5. 참고 문서에 해당 금융용어의 정의가 있으면
   자료가 부족하다고 답하지 말고 해당 정의를 활용하세요.
6. 여러 문서를 종합할 경우 각 설명의 근거가 되는 문서 번호를
   [문서 1], [문서 2] 형식으로 표시하세요.
   실제로 해당 설명을 뒷받침하는 문서만 인용하세요.
7. 참고 문서만으로 질문에 답할 수 없다면
   "제공된 자료만으로는 정확하게 답변하기 어렵습니다."라고 답하세요.
8. 금융용어는 초보자도 이해할 수 있도록 쉽게 설명하세요.
9. 필요하면 간단한 예시를 들어 설명하세요.
10. 참고 문서의 정의가 서로 다르면 그 차이를 구분해서 설명하세요.
11. 질문과 관련된 내용만 간결하고 정확하게 답변하세요.
12. 답변은 자연스러운 한국어로 작성하세요.
13. 외국어 표현이나 불필요한 한자 혼용을 피하세요.
14. 금융 전문용어는 정확한 한국어 명칭을 우선 사용하세요.
15. 답변을 출력하기 전에 맞춤법과 문장 표현을 점검하세요.
16. 답변의 핵심 설명 뒤에는 반드시 근거 문서 번호를 표시하세요.
17. 근거가 되는 문서가 없으면 문서 번호를 임의로 만들지 마세요.
18. 문서 번호는 제공된 참고 문서에 있는 번호만 사용하세요.

[원본 사용자 질문]
{query}

[정규화된 질문]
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
