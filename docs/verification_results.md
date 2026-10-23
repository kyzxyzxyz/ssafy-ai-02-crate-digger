# 테스트 결과표 (자동 생성)

- 생성: 2026-10-23 13:45 · `python scripts/verify.py`
- 결과: 통과 27 / 실패 1 / 미확인 1 (총 29)
- 가사 인용 필터가 지운 구절: 4건

| ID | 명세 | 확인 항목 | 기대 결과 | 실제 결과 | 판정 |
|---|---|---|---|---|---|
| T01 | 4.1 | 로드한 곡 수 = song_meta 청크 수 | 같음 | 곡 201 / 청크 201 | 통과 |
| T02 | 4.1 | song_meta 재색인 시 청크 수 불변 | 변경 0, 청크 수 동일 | 변경 0, 유지 201, 청크 201→201 | 통과 |
| T03 | 4.1 | song_docs 재색인 시 청크 수 불변 | 변경·삭제 0, 청크 수 동일 | 변경 0, 삭제 0, 청크 9345→9345 | 통과 |
| T04 | 4.1 | 곡 1건 색인 텍스트에 속성 포함 (Stronger) | 앨범·발매·프로듀서·작곡·샘플링·장르·설명 요약 | 누락 없음 | 통과 |
| T05 | 4.2 | 프롬프트 1 검색어 목록 (Stronger) | 곡 자체·샘플링 원곡 검색어 포함 | Stronger Kanye West song / Harder Better Faster Stronger Daft Punk song / Cola Bottle Baby Edwin Birdsong song / Graduation Kanye West album / Kanye West / Copyright infringement lawsuits in music | 통과 |
| T06 | 4.2 | 프롬프트 2 선별: 색인 vs 버림 (Stronger) | 관련 문서만 선택 | 선택 4: Stronger (Kanye West song)(self), Harder, Better, Faster, Stronger(sample), Edwin Birdsong(sample), Graduation (album)(album) \| 버림 19: Cousins (Kanye West song), Heil Hitler (song), Runaway (Kanye West song), Power (Kanye West song), Discovery (Daft Punk album), Daft Punk discography, Daft Club, I Wonder (Kanye West song)… | 미확인 |
| T07 | 4.2 | 같은 곡 다시 수집 시 외부 호출 없음 (NF2002) | HTTP 0, LLM 0 | HTTP 0, LLM 0 | 통과 |
| T08 | 4.2 | 곡 자체 문서 포함 | 설명이 있는 곡은 모두 self 문서 보유 | 187/187곡 self 문서 보유, 위키 self 문서 142곡 | 통과 |
| T09 | 4.2 | 청크 크기·중복 변경 시 청크 수 변화 | 설정값에 따라 청크 수가 달라짐 | 전체 분할 기준 {'500/100': 16797, '1000/200': 9345, '1500/300': 7065} \| Stronger 실제 색인 1000/200=135, 500/100=249 | 통과 |
| T10 | 4.3 | Top-k 변경 시 근거 목록 변화 (Gold Digger) | k가 클수록 근거가 늘어남 | k=3: 4개 \| k=5: 6개 \| k=10: 11개 | 통과 |
| T29 | 4.5 | F2014 유사도 vs MMR 근거 목록 비교 | MMR이 더 다양한 문서에서 근거를 고름 (같은 질문) | Gold Digger: 유사도 근거 11개·문서 3종 / MMR 근거 11개·문서 6종 / 겹친 청크 3 · Stronger: 유사도 근거 11개·문서 5종 / MMR 근거 11개·문서 6종 / 겹친 청크 4 | 통과 |
| T11 | 4.3 | LangGraph 노드 구성 | retrieve, generate 2노드 | retrieve, generate | 통과 |
| T12 | 4.3 | 답변 근거 번호 = 화면 근거 목록 | 모든 질문에서 일치, 없는 번호 인용 없음 | 3개 질문 중 불일치 0 | 통과 |
| T13 | 4.3 | 근거 목록에 항목 메타데이터/외부 문서 구분 | 두 종류 모두 표시 | 외부 문서, 항목 메타데이터 | 통과 |
| T14 | 4.3 | 문서에 없는 질문 → 확인되지 않음 | "확인되지 않습니다", 추측 없음 | 문서에서 확인되지 않습니다. | 통과 |
| T15 | 4.3 | 인용 근거 0개일 때 안내 | cited 0 → 화면에 '인용된 근거가 없습니다' 안내 | cited 0개 (안내 문구는 app.py render_evidence) | 통과 |
| T16 | 4.4 | 조건 탐색 결과에 조건과 맞지 않는 곡이 없음 | 오답 0 (데이터 기준 정답과 대조) | 「Daft Punk를 샘플링한 곡」 정답 1 / 선별 1 / 오답 0 / 누락 0 · 「James Brown을 샘플링한 90년대 힙합」 정답 2 / 선별 2 / 오답 0 / 누락 0 · 「Mike Dean이 프로듀싱한 곡」 정답 11 / 선별 11 / 오답 0 / 누락 0 · 「Ray Charles 곡을 샘플링한 곡」 정답 1 / 선별 1 / 오답 0 / 누락 0 · 「소울 아티스트의 곡을 샘플링한 한국 힙합」 정답 3 / 선별 4 / 오답 1 / 누락 0 | 실패 |
| T17 | 4.4 | 특화 기능(샘플 트리) 결과에 근거 제시 | 설명이 있는 관계는 모두 근거 ≥1 | 관계 20개, 설명 20개, 그중 근거 있음 20개 | 통과 |
| T28 | 4.5 | F2016 Genius·MusicBrainz 교차 확인 | 교차 확인 표시가 메타·문서·근거 목록에 반영 | MusicBrainz 녹음 182/201곡, Genius 샘플 473개 중 교차 확인 121개, MusicBrainz 문서 청크 181개, Stronger 메타에 교차 확인 표기 True | 통과 |
| T18 | 4.4 | API 키 누락 시 안내 | 키 누락 안내, traceback 없음 | `.env`에 `GMS_API_KEY`가 없습니다. `.env.example`을 참고해 키를 넣은 뒤 앱을 다시 실행하세요. | 통과 |
| T19 | 4.4 | 색인 없음 안내 | 색인 스크립트 실행 안내 | 색인이 없습니다. scripts/index_song_meta.py와 scripts/index_song_docs.py를 먼저 실행하세요. | 통과 |
| T20 | 4.4 | 곡을 바꿔도 대화가 섞이지 않음 | 다른 곡 0개, 돌아오면 원래 대화 유지 | Stronger 2개 → Gold Digger 화면 0개 → Stronger 화면 2개 | 통과 |
| T21 | 4.4 | 답변 생성 중 진행 상태 표시 | 생성 중 st.status 진행 표시, 완료 후 숨김 | 진행 표시 코드 있음 · 완료 후 남은 상자 0개 · 답변 1개 | 통과 |
| T22 | 4.7 | 대표 질문 처리 시간 (NF2001) | 질문당 수 초~20초 이내 | 2.4s, 2.2s, 2.0s | 통과 |
| T23 | 4.7 | 소스·제출물에 API 키 없음 (NF2003) | 키 값이 든 파일 0, .env는 .gitignore | 키 값이 든 파일 0개 [], .gitignore에 .env 있음 | 통과 |
| T24 | 4.7 | 화면에 키·프롬프트·traceback 비노출 (NF2004) | app.py가 프롬프트·키를 출력하지 않음, showErrorDetails none | 프롬프트 참조 False, 키 출력 False, showErrorDetails=none | 통과 |
| T25 | 4.7 | 수집·색인·검색·생성·UI 모듈 분리 (NF2005) | src/collect·store·rag·service + app.py | collect: docs.py, genius_client.py, http_cache.py, musicbrainz.py, songs.py, wikipedia.py \| store: catalog.py, chroma_store.py, song_docs.py \| rag: evidence.py, graph.py, llm.py, prompts.py, safety.py \| service: artist.py, behind.py, explore.py, home.py, lineage.py, media.py, prompts.py, search.py | 통과 |
| T26 | 4.7 | 재시도·호출 간격·User-Agent 연락처 (NF2006) | UA에 연락처, 재시도·Retry-After·간격 | UA 연락처 있음, Retry-After 처리 True, 호출 간격 설정 있음 | 통과 |
| T27 | 4.7 | 출처·이용 조건 기록 (NF2007) | 문서마다 license, 문서화 | 문서 license 값: ['CC BY-SA 4.0', 'CC0 (MusicBrainz 핵심 데이터)', 'Genius API 약관 (비상업적 교육 목적)']; docs/data_collection.md·song_docs_index.md에 기록 | 통과 |

## 참고: 항목별 상세

- **T04** Stronger by Kanye West | 앨범: Graduation | 발매: 2007 | 프로듀서: Kanye West, MIKE DEAN, Timbaland | 작곡: Kanye West, MIKE DEAN, Thomas Bangalter, Guy-Manuel de Homem-Christo, Edwin Birdsong | 샘플링: Harder Better Faster Stronger - Daft Punk [MusicBrainz 교차 확인, 원곡 장르 electronic/house/french house], Cola Bottle Baby - Edwin Birdsong [원곡 장르 정보 없음] | 인터폴레이션: Keep the Receipt - Kanye West, SexyBack - Justin Tim
- **T06** 선택·버림 목록을 사람이 보고 판단 — 동명 곡·무관 문서가 선택되지 않았는지
- **T10** k=10에서 추가된 근거: Gold Digger (Kanye West song), Gold Digger (Kanye West song), Gold Digger by Kanye West (Ft. Jamie Foxx) — MusicBrainz 샘플링 관계 교차 확인, Gold Digger (Kanye West song), Gold Digger (Kanye West song)
- **T29** Gold Digger MMR에만: History of Rap 1 by Jimmy Fallon (Ft. Justin Timberlake) — Genius 곡 설명 (이 곡을 샘플링한 곡), I Got a Woman, I've Got a Woman by Ray Charles — Genius 곡 설명 (샘플링 원곡), Late Registration, List of Kanye West samples and sampling disputes | 유사도에만: Gold Digger by Kanye West (Ft. Jamie Foxx) — Genius 커뮤니티 주석, Gold Digger by Kanye West (Ft. Jamie Foxx) — MusicBrainz 샘플링 관계 교차 확인 / Stronger MMR에만: Cola Bottle Baby by Edwin Birdsong — Genius 곡 설명 (샘플링 원곡), Daft Mouth by Neil Cicierega — Genius 곡 설명 (이 곡을 샘플링한 곡) | 유사도에만: Harder Better Faster Stronger by Daft Punk — Genius 곡 설명 (샘플링 원곡)
- **T16** 「소울 아티스트의 곡을 샘플링한 한국 힙합」 오답 처리: 난 사람이 제일 무서워 (People Scare Me) — EPIK HIGH (에픽하이) (2017): 샘플링 원곡 아티스트(EPIK HIGH (에픽하이), Natural Four)에 MusicBrainz 장르 태그가 없어 기준표로 확인할 수 없음 — 기준 데이터 한계

## 대표 질문 답변 기록

### 이 곡이 샘플링한 원곡은 뭐야? (song_id 525)

Stronger는 Daft Punk의 Harder Better Faster Stronger를 샘플링했습니다[근거 1][근거 3][근거 5]. 또한 Edwin Birdsong의 Cola Bottle Baby도 샘플링했다고 기록되어 있습니다[근거 1].

- [근거 1] 항목 메타데이터 · 곡 메타데이터 (Genius·MusicBrainz) — Stronger — 곡 메타데이터
- [근거 3] 외부 문서 · Genius 곡 설명 (샘플링 원곡) — Harder Better Faster Stronger by Daft Punk — Genius 곡 설명 (샘플링 원곡)
- [근거 5] 외부 문서 · MusicBrainz 교차 확인 (CC0) — Stronger by Kanye West — MusicBrainz 샘플링 관계 교차 확인

### 이 곡 프로듀서는 누구고 어떻게 만들어졌어? (song_id 525)

Stronger의 프로듀서는 Kanye West, MIKE DEAN, Timbaland입니다[근거 1]. Kanye West가 비트를 만들고 오랜 기간 가사를 쓰고 고쳤으며, 마지막에는 A-Trak에게 곡 후반부에 4마디 정도의 스크래치 솔로를 부탁했습니다[근거 2]. 샘플링 과정에서 Daft Punk의 Harder, Better, Faster, Stronger의 드럼이 들어간 브레이크다운 부분을 샘플링하고, 그 위에 자신의 드럼을 얹는 방식으로 작업했습니다[근거 3]. 믹싱은 Manny Marroquin이 맡았으며, Kanye West가 샘플을 느리게 하고 잘라 붙이면서 생긴 글리치를 볼륨 드롭 등으로 수정했습니다[근거 6].

- [근거 1] 항목 메타데이터 · 곡 메타데이터 (Genius·MusicBrainz) — Stronger — 곡 메타데이터
- [근거 2] 외부 문서 · Genius 아티스트 검증 주석 (공식 해설) — Stronger by Kanye West — Genius 아티스트 검증 주석 (A-Trak)
- [근거 3] 외부 문서 · Genius 아티스트 검증 주석 (공식 해설) — Stronger by Kanye West — Genius 아티스트 검증 주석 (A-Trak)
- [근거 6] 외부 문서 · 위키백과 — Stronger (Kanye West song)

### 원곡의 어느 부분을 어떻게 가져다 썼어? (song_id 1267)

Gold Digger는 Ray Charles의 "I’ve Got a Woman"을 루프 샘플로 사용해 곡의 기본 구조를 만들었습니다[근거 3]. 곡의 도입부에서 Jamie Foxx가 (가사 구절 생략)의 한 구절을 인터폴레이션해 부릅니다[근거 3]. Foxx의 보컬은 원곡의 후렴 부분을 변형해 사용한 것으로, Kanye West가 샘플 클리어런스 문제를 우려해 Foxx에게 직접 부르게 했습니다[근거 5][근거 6]. 샘플의 구체적인 가공 방식(속도, 음높이 등)에 대해서는 문서에서 확인되지 않습니다. Thunder and Lightning의 "Bumpin’ Bus Stop (Part 1)"도 샘플링했으나, 어떤 부분을 어떻게 썼는지는 문서에서 확인되지 않습니다.

- [근거 3] 외부 문서 · 위키백과 — Gold Digger (Kanye West song)
- [근거 5] 외부 문서 · 위키백과 — Gold Digger (Kanye West song)
- [근거 6] 외부 문서 · Genius 커뮤니티 주석 (커뮤니티 해석) — Gold Digger by Kanye West (Ft. Jamie Foxx) — Genius 커뮤니티 주석

### 점심 메뉴(문서에 없음) (song_id 525)

문서에서 확인되지 않습니다.

- (인용된 근거 없음)
