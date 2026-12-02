from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"

queries = [
    ("직접 질문", "구조적이익률은 어떤 지표야?", "ADDITIONAL_002", "구조적이익률"),
    ("직접 질문", "자금조달갭의 의미를 알려줘.", "ADDITIONAL_003", "자금조달갭"),
    ("직접 질문", "손실위험도가중여신비율이란?", "ADDITIONAL_001", "손실위험도가중여신비율"),
    ("직접 질문", "연체율은 무엇을 나타내는 지표야?", "ADDITIONAL_004", "연체율"),

    ("약어", "NIM의 뜻이 뭐야?", "금융용어 800선_365", "순이자마진"),
    ("약어", "RWA는 어떤 자산을 의미해?", "금융용어 800선_473", "위험가중자산"),
    ("약어", "ROE는 어떻게 계산해?", "금융용어 800선_518;KDI_2475;KDI_210", "자기자본이익률"),
    ("약어", "PF 금융이란 무엇인가요?", "KDI_197", "PF대출"),

    ("표기 변형", "고정 이하 여신 비율이란?", "금융용어 800선_46", "고정이하여신비율"),
    ("표기 변형", "위험 가중 자산의 의미는?", "금융용어 800선_473", "위험가중자산"),
    ("표기 변형", "손실 위험도 가중 여신 비율이 뭐야?", "ADDITIONAL_001", "손실위험도가중여신비율"),
    ("표기 변형", "당기 순 이익의 의미는?", "KDI_861", "당기순이익"),

    ("일상 표현", "은행에서 돈을 빌린 사람들이 제때 갚지 않는 비율을 뭐라고 해?", "ADDITIONAL_004", "연체율"),
    ("일상 표현", "회사가 이것저것 비용을 다 빼고 실제로 번 돈을 뭐라고 해?", "KDI_861", "당기순이익"),
    ("일상 표현", "은행이 예금으로 받은 돈에 비해 얼마나 많이 빌려줬는지 알고 싶어.", "KDI_1838;금융용어 800선_438", "예대율"),
    ("일상 표현", "회사가 당장 갚아야 할 빚을 감당할 수 있는지 알고 싶어.", "KDI_760", "유동성비율"),

    ("개념 중심", "일회성 손익보다 금융기관의 지속적인 이익 창출 능력을 평가하는 지표는?", "ADDITIONAL_002", "구조적이익률"),
    ("개념 중심", "총대출금과 예수금의 차이를 나타내는 지표는?", "ADDITIONAL_003", "자금조달갭"),
    ("개념 중심", "은행이 여신의 손실 위험 정도를 가중하여 건전성을 평가하는 지표는?", "ADDITIONAL_001", "손실위험도가중여신비율"),
    ("개념 중심", "은행이 예상치 못한 손실을 감당할 충분한 자본을 보유하고 있는지 판단하는 대표적인 자본적정성 지표는?", "KDI_33;금융용어 800선_746", "BIS 자기자본비율")
]

df = pd.DataFrame(
    queries,
    columns=[
        "query_type",
        "query",
        "relevant_doc_ids",
        "relevant_terms"
    ]
)

df.to_csv(
    DATA_DIR / "independent_evaluation_queries.csv",
    index=False,
    encoding="utf-8-sig"
)

# 기존 평가 질문과 중복 확인
old = pd.read_csv(
    DATA_DIR / "financial_indicator_evaluation_queries.csv"
)

print("신규 평가 질문 수:", len(df))
print("기존 질문 중복 수:", df["query"].isin(old["query"]).sum())
print("\n질문 유형별 개수:")
print(df["query_type"].value_counts())

# 정답 문서 원문 확인
original = pd.read_csv(
    DATA_DIR / "financial_final.csv"
)

ids = {
    doc_id
    for value in df["relevant_doc_ids"]
    for doc_id in value.split(";")
}

print("\n누락된 정답 ID:", ids - set(original["doc_id"]))

print("\n[정답 문서 확인]")
print(
    original.loc[
        original["doc_id"].isin(ids),
        ["doc_id", "term", "definition"]
    ].to_string(index=False)
)
