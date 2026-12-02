
# chatbot

푸른저축은행 대시보드 챗봇

## 프로젝트 목표

푸른저축은행의 공시 및 금융통계 데이터를 활용하여 기업을 분석하고, 금융용어에 대한 정보를 제공하는 Streamlit 기반 프로젝트입니다.

## 주요 분석 내용

- DART 공시 데이터 기반 기업 분석
- FISIS 금융통계정보 기반 저축은행 분석
- 주요 재무 및 건전성 지표 시각화

## 금융용어 RAG 챗봇

- 금융용어 데이터 구축
- 다국어 임베딩 모델 적용
- 벡터 검색 및 BM25 키워드 검색
- Hybrid Search
- RAG 기반 금융용어 질의응답

## 기술 스택

- Python
- Streamlit
- Pandas
- Plotly
- LangChain
- Sentence Transformers
- Supabase (PostgreSQL, pgvector)

## 실행 방법

개발 진행에 따라 업데이트 예정입니다.


---

## Hybrid RAG Retrieval

### 1. 검색 파이프라인

사용자 질문
→ Query Expansion
→ BM25 + Vector Search
→ Weighted RRF
→ Top-5 문서 반환
→ LLM 답변 생성 (후속 구현)

### 2. 데이터베이스

- Supabase: BLUE_BANK
- 전체 금융용어: 3,805개
- Vector 검색 테이블: financial_terms
- BM25 검색 테이블: financial_terms_bm25
- 문서 결합 기준: doc_id

### 3. 검색 방법

#### BM25

- Kiwi 형태소 분석
- 금융용어 사용자 사전
- 띄어쓰기 및 동의어 정규화
- 용어명 및 별칭 추가 가중치
- BM25Okapi (k1=1.5, b=0.75, epsilon=0.25)
- Title 가중치: 0.25

#### Vector Search

- Embedding: intfloat/multilingual-e5-small
- Vector DB: Supabase pgvector

#### Weighted RRF

- RRF_K: 60
- BM25 Weight: 0.4
- Vector Weight: 0.6
- Candidate_K: 5 (각 검색 방식)
- Top_K: 5

#### Query Expansion

- 규칙 기반 금융 약어 확장
- 영어 약어와 한글 금융용어 매핑
- 원본 질문 유지

### 4. 실행 환경 설정

```bash
python -m pip install -r requirements.txt
```

프로젝트 최상위 폴더에 .env 파일을 생성한다.

```env
SUPABASE_URL=프로젝트_URL
SUPABASE_ANON_KEY=Publishable_Key
```

.env 파일은 GitHub에 업로드하지 않는다.

기존 Supabase 프로젝트의 검색 테이블과
match_financial_terms RPC 함수에 대한
조회 및 실행 권한이 필요하다.

### 5. LLM 연동 방법

```python
from src.retrieval import retrieve, build_context

query = "BIS 자기자본비율이 뭐야?"

results = retrieve(query, top_k=5)
context = build_context(results)

print(context)
```

- retrieve(): 최종 검색 문서 반환
- build_context(): LLM 전달용 텍스트 생성
- 검색 객체는 캐싱하여 재사용
- LLM API 호출 및 답변 생성은 후속 구현

### 6. 주요 구현 파일

| 파일 | 역할 |
|---|---|
| src/bm25_retriever.py | BM25 키워드 검색 |
| src/supabase_search.py | Supabase 벡터 검색 |
| src/query_expansion.py | 금융 약어 확장 |
| src/hybrid_retriever.py | Weighted RRF 결합 |
| src/retrieval.py | LLM 연동용 검색 인터페이스 |
| evaluate_hybrid.py | 기존 질문 성능 평가 |
| evaluate_independent.py | 추가 질문 성능 평가 |
| tune_rrf.py | RRF 파라미터 비교 |

### 7. 성능 평가

#### 기존 평가 질문 22개 (질의 확장 적용 전)

| Method | Hit@1 | Hit@5 | MRR@5 |
|---|---:|---:|---:|
| BM25 | 0.6818 | 0.9545 | 0.7780 |
| Vector | 0.5909 | 1.0000 | 0.7667 |
| 기본 RRF | 0.5909 | 0.9545 | 0.7652 |
| Weighted RRF | 0.5909 | 1.0000 | 0.7803 |

#### 추가 평가 질문 20개

| Method | Hit@1 | Hit@5 | MRR@5 |
|---|---:|---:|---:|
| BM25 | 0.6000 | 0.7000 | 0.6417 |
| Vector | 0.5000 | 0.6500 | 0.5625 |
| Weighted RRF | 0.6000 | 0.6500 | 0.6167 |
| Weighted RRF + QE | 0.6500 | 0.7000 | 0.6667 |

### 8. 평가 및 검증 재현

```bash
python -m src.retrieval
python evaluate_independent.py
```

현재 평가 코드는 최종 검색 파이프라인을 사용한다.
실행 시 기존 평가 결과 CSV가 덮어써질 수 있으므로
필요한 경우 실행 전에 백업한다.

기존 CSV 비교 및 평가 질문 생성 코드를 실행하려면
data/financial_final.csv 원본 파일이 별도로 필요하다.

### 9. 한계 및 후속 개선 사항

- 일상적인 표현의 금융용어 검색 성능 개선
- LLM 기반 Query Rewriting 검토
- RWA 등 일부 금융 약어 검색 실패 개선
- 독립적인 미사용 평가 질문을 통한 추가 검증
- 검색 결과의 관련성 및 LLM 답변 정확도 평가
- 신규 데이터 추가 시 두 검색 테이블의 일관성 관리

기존 22개 질문은 RRF 파라미터 선정에 사용했으며,
추가 20개 질문은 오답 분석 및 질의 확장 개선에 사용했다.
따라서 위 결과를 독립적인 최종 일반화 성능으로
해석하지 않는다.

또한 질의 확장은 Hybrid에만 적용했으므로
검색 방식 자체의 성능 차이와 질의 확장의 효과를
완전히 분리한 비교는 아니다.
