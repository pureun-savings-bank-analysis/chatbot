import re


# 1. 금융 약어 사전

ABBREVIATION_MAP = {
    "BIS": "BIS 자기자본비율",
    "RWA": "위험가중자산",
    "ROA": "총자산이익률",
    "ROE": "자기자본이익률",
    "ROI": "투자수익률",
    "NIM": "순이자마진",
    "NPL": "고정이하여신",
    "LDR": "예대율",
    "PF": "프로젝트파이낸싱 PF대출"
}


# 2. 질의 확장 함수

def expand_query(query):

    expanded_terms = []

    for abbreviation, term in ABBREVIATION_MAP.items():

        pattern = (
            rf"(?<![A-Za-z0-9])"
            rf"{re.escape(abbreviation)}"
            rf"(?![A-Za-z0-9])"
        )

        if re.search(pattern, query, re.IGNORECASE):

            if term not in query:
                expanded_terms.append(term)

    return " ".join([query] + expanded_terms).strip()


# 3. 독립 실행 테스트

if __name__ == "__main__":

    queries = [
        "NIM의 뜻이 뭐야?",
        "RWA는 어떤 자산을 의미해?",
        "roa가 뭐야?",
        "BIS와 ROE의 차이는?",
        "연체율이 뭐야?"
    ]

    for query in queries:
        print("원본:", query)
        print("확장:", expand_query(query))
        print()