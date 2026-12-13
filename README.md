# company-analysis-dashboard

푸른저축은행 기업분석 대시보드 (Streamlit). 데이터는 Supabase 테이블 5개에서 읽습니다.

## 팀 합의 사항

| 항목 | 결정 |
| --- | --- |
| Python | 3.12 고정 (`.python-version`) |
| 패키지 · 가상환경 | `uv`, 버전 고정 파일 `uv.lock` (커밋 필수) |
| Streamlit | 1.67.0 고정 |
| 데이터 | Supabase, 연결은 `supabase-py` |
| 차트 | Plotly |
| 스타일 | 색 · 배경은 `.streamlit/config.toml`, 추가 CSS는 `core/ui.py` 한 곳에만. 페이지 파일에서 CSS 직접 작성 금지 |
| 린터 + 포매터 | `ruff` (설정: `pyproject.toml`) |
| 커밋 전 검사 | `pre-commit` + ruff |

## 처음 세팅하기

1. **uv 설치** (한 번만)
   - macOS · Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
2. **저장소 받기**: `git clone <저장소 주소>` 후 `cd company-analysis-dashboard`
3. **환경 만들기**: `uv sync` — `.venv/`가 생기고 `uv.lock`에 적힌 버전 그대로 설치됩니다.
4. **커밋 전 검사 켜기**: `uv run pre-commit install`
5. **Supabase 접속 정보 넣기**
   - `.streamlit/secrets.toml.example`을 같은 폴더에 `secrets.toml`로 복사
     (Windows: `copy .streamlit\secrets.toml.example .streamlit\secrets.toml`)
   - 팀에서 공유받은 `url`과 publishable(anon) `key`를 채움
6. **실행 확인**: `uv run streamlit run app.py` → 통합 페이지가 뜨면 완료 (연결이 안 되면 "데이터베이스에 연결할 수 없습니다" 안내가 뜸)
7. **VS Code**: 추천 확장(Python, Ruff) 설치 알림이 뜨면 설치하고, 인터프리터는 `.venv`를 선택

## 자주 쓰는 명령

| 하는 일 | 명령 |
| --- | --- |
| 앱 실행 | `uv run streamlit run app.py` |
| 테스트 | `uv run pytest` |
| 린트 + 자동 수정 | `uv run ruff check --fix .` |
| 포맷 | `uv run ruff format .` |
| 전체 파일 사전 검사 | `uv run pre-commit run --all-files` |
| 패키지 추가 | `uv add <패키지>` (개발용은 `uv add --dev <패키지>`) → `pyproject.toml` · `uv.lock` 함께 커밋 |

`pip install`은 쓰지 않습니다. 패키지는 반드시 `uv add`로 추가해야 팀원 모두 같은 버전을 씁니다.

## 페이지 구성

| 메뉴 | 파일 | 내용 | 읽는 테이블 |
| --- | --- | --- | --- |
| 🏠 통합 | `views/overview.py` | 기업 소개 · KPI 5개 · 분석 결과 3영역(위기상황분석 · 원인 분석 · 전략) · 결론 | metrics · bis_contrib · stress_base |
| 📈 재무 지표 | `views/financials.py` | 현황 이상 신호 4개 · 영역별 탭(수익성 · 유동성 · 자산건전성 · 자본적정성 · 영역 간 연결) | metrics |
| ⚡ 위기상황분석 | `views/stress.py` | 시나리오별 BIS 경로 · 전략 적용 비교 · 전략별 최저 BIS · 기준 시점별 하락폭 | stress_base, stress_solution, stress_past |
| 🔍 원인 분석 | `views/drivers.py` | BIS 기여도 분해 (누적 · 반기) · 타 저축은행 평균 비교 | bis_contrib |
| 🎛️ 전략 시뮬레이터 | `views/simulator.py` | RWA 감축 · 배당 조정 · 목표 BIS 역산 | stress_base, stress_solution, metrics |

## 사이드바 · 금융용어 챗봇

- 사이드바는 위에서부터 은행 이름 · 메뉴 · 금융용어 챗봇 카드 순서다. Streamlit 기본 메뉴는 숨기고(`position="hidden"`) `ui.sidebar_nav()`가 `PAGES`대로 직접 그린다.
- 챗봇은 **UI만 있고 아직 연결되지 않았다**. 연결할 때는 `core/chatbot.py`의 `answer()`만 바꾸고 `CONNECTED = True`로 바꾼다 ('준비 중' 표시가 사라짐). 답변은 `Answer(text, pages, related)` — 관련 화면(`pages`)은 '…에서 보기' 링크, `related`는 '이어서 물어보기' 버튼이 된다.
- 화면별 추천 용어는 `core/data.py`의 `PAGE_TERMS` (키 = 페이지 제목).

## 데이터 (Supabase)

데이터 출처 · 판정 기준 · 산식은 별도 문서 「푸른저축은행 기업분석 대시보드 — 데이터 · 방법론」에 정리했다.

| 테이블 | 행 수 | 내용 |
| --- | --- | --- |
| `metrics` | 572 | 재무 지표 분기 시계열 — 푸른저축은행 · 타 저축은행 평균(FISIS 78개) · 대출 구성 비중 포함 |
| `bis_contrib` | 374 | BIS 기여도 분해 — 누적 · 반기 |
| `stress_base` | 614 | 위기상황분석 2026.06 기준 — 시나리오 2개 × step 0~6 |
| `stress_solution` | 394 | 솔루션 1 · 2 적용 위기상황분석 |
| `stress_past` | 682 | 과거 기준 시점(2009.12 · 2021.12) 위기상황분석 — 같은 충격을 과거 재무 상태에 적용 |

- 조회는 `core/data.py`의 `fetch_table()` 하나로 한다 (1,000행씩 나눠 읽기 · 1시간 캐시). DB 값을 바꾼 뒤 바로 보려면 앱 오른쪽 위 메뉴 → Clear cache.
- 기준값 · 프리셋(목표 BIS, 감축액, 배당)은 `core/model.py`가 DB 값에서 계산한다. DB에 없는 분석 가정(가정 순이익 등)만 `core/model.py` 맨 위 상수로 둔다.
- `uv run pytest`의 `tests/test_model.py`가 산식으로 다시 계산한 위기상황분석 14개 경로를 DB 값과 대조한다.

## 폴더 구조와 역할

```
app.py                 진입점 — 메뉴(st.navigation)에 페이지 등록
core/
  data.py              데이터 읽기 (Supabase 연결 · 조회)
  model.py             계산기 및 재무지표 산식
  ui.py                공통 화면 요소 · 사이드바 (공통 CSS도 여기에만)
  summary.py           통합 페이지 재료 — 기업 소개 · KPI · 분석 결과 3영역 · 결론 문장
  fin.py               재무 지표 페이지 재료 — 이상 신호 · 탭별 차트와 인사이트 문장
  headline.py          페이지 질문(제목 아래 타원) · 하단 💡 결론 문장 · 통합 메인 문제 (숫자는 DB에서 계산)
  chatbot.py           금융용어 챗봇 답변 — 연결 지점 (지금은 '준비 중' 답변)
views/                 페이지 파일 (*.py)
assets/logo.png        로고 (통합 페이지 기업 소개)
tests/                 pytest 테스트
.streamlit/
  config.toml          테마 (색 · 배경)
  secrets.toml.example Supabase 접속 정보 양식 (실제 secrets.toml 은 커밋 금지)
```

## 코드 작성 규칙

1. **페이지 파일(`views/*.py`)에는 계산식과 숫자를 직접 쓰지 않는다.** `core/`의 재료를 import 해서 화면에 배치만 한다.
2. **산식은 `core/model.py`에만**, streamlit 코드 없이 순수 함수로 작성한다.
3. **데이터 읽기는 `core/data.py`에만.** 페이지에서 supabase 클라이언트를 직접 쓰지 않는다. 조회 함수에는 `@st.cache_data(ttl=...)`를 붙인다.
4. **CSS는 `core/ui.py` 한 곳에만.** 테마 색은 `.streamlit/config.toml`.
5. **위젯 key는 페이지별 접두어를 붙인다** (예: `drv_`, `st_`, `sim_`). 여러 페이지가 공유하는 키는 아래 표에 등록한다.

| 공유 session_state 키 | 쓰는 곳 | 내용 |
| --- | --- | --- |
| `strategy` | 전략 시뮬레이터 → 위기상황분석 | 시뮬레이터에서 마지막으로 설정한 전략 (`Strategy.to_dict()`) |
| `chat_open` · `chat_msgs` | 사이드바 금융용어 챗봇 (`core/ui.py`) | 챗봇 카드 펼침 여부 · 대화 내용 (페이지를 옮겨도 유지) |
| `chat_chip` · `chat_q` | 사이드바 금융용어 챗봇 | 용어 버튼 · 입력창 위젯 값 (처리 후 비움) |

## 보안 규칙

- 대시보드에는 Supabase **publishable(anon) 키만** 쓴다. secret(service_role) 키는 저장소 · `secrets.toml`에 절대 넣지 않는다.
- `.streamlit/secrets.toml`은 `.gitignore`에 등록되어 있다. 접속 정보는 메신저 등 별도 채널로 공유한다.

## Git 규칙

- `main` 직접 푸시 금지 → 기능별 브랜치 → PR → 1명 리뷰 후 병합
- 커밋 메시지: `feat:` 기능, `fix:` 수정, `data:` 데이터, `docs:` 문서, `chore:` 설정
