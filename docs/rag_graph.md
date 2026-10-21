# LangGraph 답변 생성과 근거 표시 (작업 순서 5)

- 실행일: 2026-10-21
- 코드: `src/rag/graph.py`(그래프), `src/rag/evidence.py`(근거 병합·인용 추출), `src/rag/prompts.py`(프롬프트 3)
- 확인 CLI: `python scripts/ask.py --song 525 "질문"` (`--top-k N`, `--mmr`, `--all`, `--graph`, `--find 제목`)

## 그래프 구조 (F2007)

`python scripts/ask.py --graph` 출력:

```mermaid
graph TD;
	__start__([<p>__start__</p>]):::first
	retrieve(retrieve)
	generate(generate)
	__end__([<p>__end__</p>]):::last
	__start__ --> retrieve;
	retrieve --> generate;
	generate --> __end__;
```

상태(`RagState`): `song_id, question, history, top_k, use_mmr, evidences, answer, cited`. UI 진행 표시용으로 노드 단위 `stream()`도 제공한다.

## retrieve (F2006)

1. `song_meta`에서 선택 곡 청크를 **검색 없이 ID로 바로** 가져온다 → 항상 [근거 1].
2. `song_docs`에서 `filter={"song_id": 선택 곡}`으로 범위를 좁혀 유사도 Top-k (`config.yaml` `retrieve.top_k`, 기본 5). `retrieve.mmr.enabled`이면 MMR(fetch_k 30 → k 10).
3. 병합: 메타 근거를 앞에 두고, 같은 청크 ID나 같은 본문(공백·대소문자 정규화)은 한 번만 남긴 뒤 1부터 번호를 매긴다.

## generate (F2007, F2008)

- 프롬프트 3: 근거 문서만 사용, 없으면 "문서에서 확인되지 않습니다."(근거 번호 없이), 사실 문장마다 `[근거 N]`, 커뮤니티 주석은 해석으로 구분, 표절 질문은 "판정: 사실 / 거짓 / 문서로 확인 불가"를 먼저, 가사 인용 금지, 한국어 "~습니다"체.
- 근거는 `[근거 N] (항목 메타데이터 | 외부 문서 · 출처 유형 · 제목)` 머리줄과 본문으로 LLM에 전달한다.
- 답변 본문에서 `[근거 N]`, `[근거 1, 3]`을 정규식으로 찾아, **실제로 인용되고 존재하는 번호만** 번호 순으로 `cited`에 남긴다. 인용이 0개면 "답변에 인용된 근거가 없습니다."를 표시한다.

출처 유형 표시:

| 구분 | 출처 유형 라벨 |
|---|---|
| 항목 메타데이터 | Genius 곡 메타데이터 |
| 외부 문서 | Genius 곡 설명 / Genius 곡 설명 (샘플링 원곡) |
| 외부 문서 | Genius 아티스트 검증 주석 (공식 해설) — 제목에 작성자 이름 (예: A-Trak) |
| 외부 문서 | Genius 커뮤니티 주석 (커뮤니티 해석) |
| 외부 문서 | 위키백과 / 위키백과 (한국어) |

## 테스트 결과

| # | 곡 | 질문 | 결과 | 인용 근거 |
|---|---|---|---|---|
| 1 | Stronger | 이 곡이 샘플링한 원곡은 뭐야? | Daft Punk "Harder, Better, Faster, Stronger", 그 원곡이 다시 Edwin Birdsong "Cola Bottle Baby"를 샘플링 | 메타, Daft Punk Genius 설명 |
| 2 | Stronger | 프로듀서는 누구고 어떻게 만들어졌어? | 프로듀서 3명, 비트 제작·가사 수정 과정, 브레이크다운 샘플링, Manny Marroquin 믹싱 | 메타, A-Trak 검증 주석 2개, 위키 |
| 3 | Gold Digger | Ray Charles 노래 표절이라는데 사실이야? | **판정: 거짓** — 샘플링·인터폴레이션이고 Ray Charles가 작곡 크레딧에 있음, 샘플 클리어런스가 어려워 Foxx가 인터폴레이션 녹음 | 메타, 주석 2개 |
| 4 | Stronger | Daft Punk 표절이라는 말이 있던데 사실이야? | **판정: 거짓** — Daft Punk 멤버가 작곡 크레딧에 있음 | 메타, Daft Punk Genius 설명 |
| 5 | Stronger | 녹음하던 날 점심으로 뭘 먹었어? (문서에 없음) | "문서에서 확인되지 않습니다." | 0개 → "답변에 인용된 근거가 없습니다." 안내 |
| 6 | 신발장 (에픽하이) | 이 곡이 샘플링한 원곡은 뭐야? | 에픽하이 "당신의 조각들 (Pieces Of You)" | 메타 |

### Top-k 비교 (Gold Digger, 표절 질문)

| top_k | 검색된 근거 | 구성 | 답변 차이 |
|---|---|---|---|
| 3 | 4개 | 메타 + 원곡 I Got a Woman 문서 3개 | 크레딧만으로 판정, Gold Digger 자체 제작 사정은 언급 못 함 |
| 5 (기본) | 6개 | + Gold Digger 주석 2개 | 샘플 클리어런스 사정과 Foxx 인터폴레이션까지 설명 |
| 10 | 11개 | + Gold Digger 위키 2개, Genius 곡 설명 | 근거는 늘지만 답변 내용은 5와 비슷, 프롬프트가 길어짐 |

→ 기본값 5 유지. 3이면 선택 곡 자체 문서가 원곡 문서에 밀려 빠질 수 있고, 10은 근거 대비 답변 개선이 작다.

## 겪은 문제와 해결

1. **인용을 문단 끝에 몰아 붙임** → 프롬프트 3에 "사실 문장마다, 몰아서 붙이지 않는다" 규칙과 예시 추가.
2. **"확인되지 않습니다" 문장에도 근거 번호를 붙여 근거 목록이 오해를 줌** → 확인 불가 문장에는 번호를 붙이지 않도록 규칙 추가. 이후 인용 0개 → 안내 표시 확인.
3. **표절 판정이 모순**("크레딧에 원작자가 있어 표절이 아니다"라면서 "확인 불가") → 판정 기준 명시: 샘플링 관계·원작자 크레딧이 근거에 있으면 "거짓", "확인 불가"는 관계 근거가 전혀 없을 때만.
4. **gpt-4.1-mini가 근거를 반대로 읽음**: 주석의 "West had difficulty clearing the sample"을 "허가를 받고 진행된 작업"으로 씀 → 답변 생성만 `gpt-4.1`(`llm.answer_model`)로 바꾸자 "클리어런스에 어려움을 겪어 Foxx가 인터폴레이션을 녹음"으로 바르게 씀. 검색어 추출·선별은 mini 유지.
5. **1인칭 검증 주석의 화자 혼동**: A-Trak의 "I have a small four-bar scratch solo"를 mini는 Timbaland, gpt-4.1은 Kanye의 일로 씀 → 수집 단계에서 검증 주석 제목과 본문 첫 줄에 작성자(`authors`의 검증 아티스트)를 넣음(86건 중 70건). 재색인 시 바뀐 81청크만 다시 임베딩.

## 남은 한계

- "커뮤니티 해석에 따르면" 머리말은 모델이 항상 지키지는 않는다("~라는 설명이 있습니다" 정도로 완화). 대신 근거 목록에 "Genius 커뮤니티 주석 (커뮤니티 해석)" 라벨이 항상 붙어 화면에서 구분된다.
- Gold Digger 주석에 있는 Thunder and Lightning "Bumpin' Bus Stop" 무단 샘플링 소송은 Ray Charles 질문에서는 언급되지 않는다(질문 범위 밖이라 정상 동작으로 본다).
