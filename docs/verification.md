# 검증 결과 — Crate Digger

| 항목 | 내용 |
|---|---|
| 검증일 | 2026-10-23 (곡 201곡 · `song_meta` 201청크 · `song_docs` 9,345청크 기준) |
| 실행 | `python scripts/verify.py` → [테스트 결과표(자동 생성)](verification_results.md), 원자료 `verification_results.json` |
| 자동 테스트 | **통과 27 / 실패 1 / 미확인 1** (총 29) |
| 실패 1건 | T16 — 조건 탐색 1건이 기준표와 다름. 앱의 답은 맞는 쪽에 가깝고 **기준 데이터(MusicBrainz 장르 태그)가 빠진 한계** (아래 2.2) |
| 미확인 1건 | T06 — 프롬프트 2 선별 결과는 사람이 판단할 항목. 아래 2.2에서 수동 검토해 통과로 판정 |

관련 문서: [요구사항 정의서](requirements_definition.md) · [RAG 파이프라인 설계문서](rag_pipeline_design.md) · [셀프 체크리스트](self_checklist.md) · [README](../README.md)

---

## 1. 요구사항 대조표

판정: 통과 / 실패 / 미확인 / 미선택(심화 과제를 고르지 않음)

### 1.1 필수 기능

| ID | 요구사항 | 구현 위치 | 확인 | 판정 |
|---|---|---|---|---|
| F2001 | 항목 메타데이터 로드, 1건 = 1텍스트, 약 100건 이상 | `scripts/collect_songs.py`, `src/collect/songs.py` `meta_text` | T01 201곡, T04 색인 텍스트 속성 | 통과 |
| F2002 | 임베딩 색인, 청크 수 확인, 재실행 시 중복 없음 | `scripts/index_song_meta.py`, `src/store/chroma_store.py` `upsert_documents`, 사이드바 색인 건수 | T01, T02 (변경 0, 201→201) | 통과 |
| F2003 | 전문가 역할 프롬프트 1, 항목 자체 문서 항상 포함, 파싱 가능한 형식 | `src/rag/prompts.py` `QUERY_*`, `src/collect/docs.py` | T05 (JSON 배열, 곡 자체·원곡 검색어 포함) | 통과 |
| F2004 | 검색 → 프롬프트 2 선별, 항목 자체 문서 우선, 본문·원문 출처, 수집 검색어 재수집 금지 | `src/rag/prompts.py` `SELECT_*`, `src/collect/docs.py`, `src/collect/wikipedia.py` | T06(수동), T07 (HTTP 0·LLM 0), T08 (187/187) | 통과 |
| F2005 | 청킹(설정값), 별도 컬렉션, 제목·출처·관련 항목 저장, 덮어쓰지 않는 ID | `src/store/song_docs.py`, `config.yaml` `chunk` | T03, T09 | 통과 |
| F2006 | 메타 청크 항상 포함, 유사도 검색, 병합·중복 제거, Top-k 설정 | `src/rag/graph.py` `retrieve`, `src/rag/evidence.py` `merge_evidence` | T10 (k=3/5/10 → 근거 4/6/11) | 통과 |
| F2007 | LangGraph 2노드, 프롬프트 3, 출처 유형 구분, 근거 없으면 확인되지 않음 | `src/rag/graph.py`, `src/rag/prompts.py` `ANSWER_*` | T11, T13, T14 | 통과 |
| F2008 | 근거 번호, 인용 근거만 표시, 제목·원문 출처, 인용 0개 안내 | `src/rag/evidence.py` `cited_evidence`, `app.py` `render_evidence` | T12 (불일치 0), T15 | 통과 |
| F2009 | 항목 선택, 항목별 대화 기록 분리 | `app.py` 사이드바, `session_state.chats` | T20 (AppTest) | 통과 |
| F2010 | 도메인 특화 기능, 문서 근거 제시 | 샘플 트리: `src/service/lineage.py`, `app.py` | T17 (관계 20개 모두 근거 있음, 근거 없는 설명은 코드로 차단) | 통과 |
| F2011 | 자연어 조건 → 맞는 항목만 → 선택 시 대화로 | `src/service/search.py`, `app.py` 사이드바 조건 탐색 | T16 (조건 5개 중 4개 오답 0·누락 0, 1건은 기준 데이터 한계), 화면에서 결과 → 대화 이동 | 통과 (한계 기록) |
| F2012 | 수집·생성 진행 상태, 색인 없음·키 누락 안내, 위험 도메인 면책 | `app.py` `st.status`·`run_collect`·시작 시 점검 | T18, T19, T21. 위험 도메인 아님 → 면책 해당 없음 | 통과 |

### 1.2 심화 기능

| ID | 요구사항 | 구현·확인 | 판정 |
|---|---|---|---|
| F2013 | HTML/CSS/JS 프론트 + 서버 분리 | 구현하지 않음 (Streamlit) | 미선택 |
| F2014 | MMR 검색, 유사도와 결과 비교 | `config.yaml` `retrieve.mmr`, `graph.py` `max_marginal_relevance_search`. T29 비교 (아래 3장) | 통과 |
| F2015 | RAG 전후 품질 비교 | 구현하지 않음 | 미선택 |
| F2016 | 여러 종류 출처 결합·구분 표시 | 위키백과·Genius 곡 설명·Genius 검증 주석·Genius 커뮤니티 주석·MusicBrainz를 함께 색인, 근거 목록에 출처 종류 라벨. T13, T28 | 통과 |

### 1.3 비기능 요구사항

| ID | 요구사항 | 구현 | 확인 | 판정 |
|---|---|---|---|---|
| NF2001 | 처리 시간 | 답변 생성만 gpt-4.1, 나머지 mini + 캐시 | T22 대표 질문 2.4s · 2.2s · 2.0s | 통과 |
| NF2002 | 수집 캐시 | `data/cache/`(Genius·위키·MusicBrainz·LLM), `data/collected_queries.json`, 곡 단위 건너뛰기, 텍스트 해시 재색인 생략 | T02, T03, T07 | 통과 |
| NF2003 | API 키 관리 | `.env`(gitignore), `.env.example` | T23 (키 값이 든 파일 0) | 통과 |
| NF2004 | 내부 정보 비노출 | 안내 문구만, traceback은 서버 콘솔, `showErrorDetails = "none"`, 프롬프트 미표시 | T24 | 통과 |
| NF2005 | 모듈 분리 | `src/collect` · `src/store` · `src/rag` · `src/service` · `app.py`·`src/ui` | T25 | 통과 |
| NF2006 | 외부 API 예절 | 재시도 3회, 호출 간격, 429 `Retry-After`, User-Agent 연락처 | T26 | 통과 |
| NF2007 | 출처·이용 조건 | 문서마다 `license`, README·사이드바 표기, 가사 미수집 | T27 | 통과 |

---

## 2. 테스트 결과표

전체 표와 대표 질문 답변 원문은 [verification_results.md](verification_results.md).

### 2.1 결과 요약

| ID | 명세 | 확인 항목 | 실제 결과 | 판정 |
|---|---|---|---|---|
| T01 | 4.1 | 곡 수 = song_meta 청크 수 | 201 / 201 | 통과 |
| T02 | 4.1 | song_meta 재색인 시 청크 수 불변 | 변경 0, 201→201 | 통과 |
| T03 | 4.1 | song_docs 재색인 시 청크 수 불변 | 변경 0, 삭제 0, 9,345→9,345 | 통과 |
| T04 | 4.1 | 곡 1건 색인 텍스트 속성 (Stronger) | 누락 없음 | 통과 |
| T05 | 4.2 | 프롬프트 1 검색어 (Stronger) | 곡 자체, 원곡 2곡, 앨범, 아티스트, 샘플 저작권 소송 — 6개 | 통과 |
| T06 | 4.2 | 프롬프트 2 선별: 색인 vs 버림 (Stronger) | 선택 4 / 버림 19 — 아래 수동 검토 | 통과(수동) |
| T07 | 4.2 | 같은 곡 다시 수집 시 외부 호출 | HTTP 0, LLM 0 | 통과 |
| T08 | 4.2 | 곡 자체 문서 포함 | 설명이 있는 187/187곡 self 문서 보유, 위키 self 142곡 | 통과 |
| T09 | 4.2 | 청크 크기·중복 변경 → 청크 수 | 500/100: 16,797 · 1000/200: 9,345 · 1500/300: 7,065 / Stronger 135 vs 249 | 통과 |
| T10 | 4.3 | Top-k 변경 → 근거 목록 | k=3: 4 · k=5: 6 · k=10: 11 | 통과 |
| T11 | 4.3 | LangGraph 노드 | retrieve, generate | 통과 |
| T12 | 4.3 | 답변 근거 번호 = 화면 근거 목록 | 3개 질문 불일치 0 | 통과 |
| T13 | 4.3 | 메타/외부 문서 구분 | 두 종류 모두 표시 | 통과 |
| T14 | 4.3 | 문서에 없는 질문 | "문서에서 확인되지 않습니다." | 통과 |
| T15 | 4.3 | 인용 근거 0개 안내 | cited 0 → 안내 문구 | 통과 |
| T16 | 4.4 | 조건 탐색 결과에 맞지 않는 곡 없음 | 조건 5개 중 4개 오답 0·누락 0, 1개 오답 1 (기준 데이터 한계) | 실패 |
| T17 | 4.4 | 특화 기능 결과에 근거 | 관계 20개, 설명 20개, 근거 있음 20개 | 통과 |
| T18 | 4.4 | API 키 누락 안내 | `.env`에 `GMS_API_KEY`가 없다는 안내, traceback 없음 | 통과 |
| T19 | 4.4 | 색인 없음 안내 | 색인 스크립트 실행 안내 | 통과 |
| T20 | 4.4 | 곡을 바꿔도 대화가 섞이지 않음 | Stronger 2개 → Gold Digger 0개 → Stronger 2개 | 통과 |
| T21 | 4.4 | 답변 생성 중 진행 상태 | 진행 표시 코드 있음, 완료 후 실패 상자 없음 | 통과 |
| T22 | 4.7 | 대표 질문 처리 시간 | 2.4s, 2.2s, 2.0s | 통과 |
| T23 | 4.7 | 소스·제출물에 API 키 없음 | 0개 파일, `.gitignore`에 `.env` | 통과 |
| T24 | 4.7 | 화면에 키·프롬프트·traceback 비노출 | 없음, `showErrorDetails=none` | 통과 |
| T25 | 4.7 | 모듈 분리 | collect / store / rag / service / app.py | 통과 |
| T26 | 4.7 | 재시도·호출 간격·User-Agent | 모두 있음 | 통과 |
| T27 | 4.7 | 출처·이용 조건 기록 | CC BY-SA 4.0 · Genius API 약관 · CC0 | 통과 |
| T28 | 4.5 | F2016 교차 확인 | MusicBrainz 녹음 182/201곡, Genius 샘플 473개 중 121개 교차 확인, MusicBrainz 문서 181청크 | 통과 |
| T29 | 4.5 | F2014 유사도 vs MMR | Gold Digger 문서 3종 → 6종, Stronger 5종 → 6종 | 통과 |

### 2.2 수동 판정과 실패 항목 설명

**T06 — 프롬프트 2 선별 (Stronger)**: 고른 4개는 Stronger 곡 문서(self), 원곡 Harder, Better, Faster, Stronger(sample), 그 원곡이 샘플링한 Edwin Birdsong(sample), 수록 앨범 Graduation(album)이다. 버린 19개는 같은 아티스트의 다른 곡, 제목만 같은 다른 곡, 질문과 무관한 문서다. 동명 곡·무관한 문서가 선택되지 않았고 곡 자체 문서가 빠지지 않아 **통과**로 판정한다.

**T16 — 조건 탐색 (실패 1건)**

| 조건 | 정답 | 선별 | 오답 | 누락 |
|---|---|---|---|---|
| Daft Punk를 샘플링한 곡 | 1 | 1 | 0 | 0 |
| James Brown을 샘플링한 90년대 힙합 | 2 | 2 | 0 | 0 |
| Mike Dean이 프로듀싱한 곡 | 11 | 11 | 0 | 0 |
| Ray Charles 곡을 샘플링한 곡 | 1 | 1 | 0 | 0 |
| 소울 아티스트의 곡을 샘플링한 한국 힙합 | 3 | 4 | 1 | 0 |

- 오답으로 세어진 곡은 에픽하이 "난 사람이 제일 무서워 (People Scare Me)"다. 이 곡이 샘플링한 Natural Four는 실제로 70년대 소울 그룹이라 **앱의 선별은 맞는 쪽에 가깝다.** 정답 기준표는 원곡 아티스트의 MusicBrainz 장르 태그로 만드는데, Natural Four에는 장르 태그가 없어 기준표가 "소울 아님"으로 본다.
- 기준 데이터를 손으로 고치지 않고 **기준 데이터 한계로 기록**했다. `verify.py`가 오답마다 원곡 아티스트의 장르 태그 누락 여부를 비고에 자동으로 남긴다.
- 이전 실행에서 있던 "90년대" 조건에 1989년 곡이 들어간 오답은, 조건의 연도 범위를 코드가 한 번 더 거르도록 고쳐 없앴다(`src/service/search.py` `year_range`).

---

## 3. 심화 기능 결과 비교 (필수 구현과의 비교)

### F2014 — 유사도 검색(기본) vs MMR

질문 "원곡의 어느 부분을 어떻게 가져다 썼어?", 둘 다 메타 1 + 외부 문서 10.

| 곡 | 유사도 (Top 10) | MMR (후보 30 → 10, λ 0.5) | 겹친 청크 |
|---|---|---|---|
| Gold Digger | 문서 3종 — 곡 위키에 몰림 | 문서 6종 — 원곡 I Got a Woman Genius 설명, 앨범 Late Registration, 샘플 분쟁 정리 문서, 이 곡을 샘플링한 곡 설명 추가 | 3 |
| Stronger | 문서 5종 | 문서 6종 | 4 |

판단: MMR은 같은 문서의 비슷한 청크가 몰리는 것을 막고 원곡 쪽 근거를 늘린다. 대신 한 문서에 답이 몰린 질문(제작 비하인드의 검증 주석)에서는 그 청크를 밀어낸다. 선택 곡으로 범위를 좁힌 검색이라 중복이 크지 않아 **기본값은 유사도 검색**으로 두고 `config.yaml`로 켤 수 있게 했다.

### F2016 — 여러 문서 출처

| 출처 종류 | 청크 | 근거 표시 라벨 |
|---|---|---|
| 위키백과 (영어·한국어) | 5,678 | 위키백과 / 위키백과 (한국어) |
| Genius 주석 | 2,532 | Genius 아티스트 검증 주석 (공식 해설) / Genius 커뮤니티 주석 (커뮤니티 해석) |
| Genius 곡 설명 | 954 | Genius 곡 설명 (샘플링 원곡 · 이 곡을 샘플링한 곡) |
| MusicBrainz | 181 | MusicBrainz 교차 확인 (CC0) |

출처마다 수집·청킹 방식을 다르게 한 이유는 [설계문서 3장](rag_pipeline_design.md#출처-종류에-따라-수집-방식을-다르게-한-이유-f2016).

---

## 4. 실행 결과 화면

| 확인 항목 | 화면 |
|---|---|
| 답변과 인용 근거 (F2007·F2008) | [Stronger 답변](screenshots/answer_stronger.png) · [Gold Digger 답변](screenshots/answer_gold_digger.png) |

명세 4장의 나머지 화면 증빙은 [셀프 체크리스트](self_checklist.md#화면-캡처-목록)의 캡처 목록대로 `docs/screenshots/`에 추가한다.

---

## 5. 제출 전 점검 목록 (명세 4.8)

| 항목 | 결과 |
|---|---|
| 필수 기능 F2001~F2012가 모두 동작한다 | 통과 — 자동 테스트 T01~T21. T16의 1건은 기준 데이터 한계로 기록 |
| 선택한 심화 기능이 동작하고 필수 기능의 결과와 비교되어 있다 | 통과 — F2014(T29, 3장), F2016(T13·T28, 3장) |
| 증명을 위한 스크린샷 항목을 모두 첨부했다 | **진행 중** — 답변 화면 2장 첨부, 나머지는 [캡처 목록](self_checklist.md#화면-캡처-목록) |
| 요구사항 정의서 · RAG 파이프라인 설계문서 · 소스코드 · README.md를 모두 포함했다 | 통과 |
| 검증 결과(요구사항 대조표, 테스트 결과표, 셀프·상호 체크리스트)를 포함했다 | 셀프 통과 / **상호 체크리스트는 옆 교육생 점검 후 기입** |
