# Crate Digger — 샘플링 원곡 탐색 RAG 서비스

곡을 고르면 그 곡이 **샘플링한 원곡**, 그 원곡을 **다시 가져다 쓴 곡**, **제작 비하인드**를 근거 문서와 함께 보여 주는 RAG 기반 음악 지식 서비스입니다. AI 코어 프로젝트 2회차 결과물입니다.

- 도메인: 힙합·일렉트로닉·R&B 곡의 샘플링 관계와 제작 과정
- 데이터: Genius 곡 **201곡**(27명 아티스트, 1969~2025) + 외부 문서 3,951건(위키백과·Genius 곡 설명·Genius 주석·MusicBrainz)
- 색인: `song_meta` 201청크 · `song_docs` 9,345청크 (ChromaDB)
- 구현: Python 3.11 · Streamlit 1.62 · LangChain 1.3 / LangGraph 1.2 · ChromaDB 1.5 · SSAFY GMS(OpenAI 호환)

| 문서 | 내용 |
|---|---|
| [요구사항 정의서](요구사항%20정의서.md) | 도메인 선택 근거, 기능·비기능 요구사항 표 (F2001~F2016, NF2001~NF2007) |
| [RAG 파이프라인 설계문서](RAG%20파이프라인%20설계문서.md) | 컬렉션 구조, 수집·청킹·색인, 병합, 프롬프트, 설정값 비교, 근거 표시, 특화 기능 설계 이유 |
| [검증 결과](검증%20결과.md) | 요구사항 대조표, 테스트 결과표, 제출 전 점검 |
| [셀프 체크리스트](셀프%20체크리스트.md) | 명세 4장 확인 항목별 셀프·상호 점검 |
| [테스트 결과표(자동 생성)](docs/verification_results.md) | `scripts/verify.py` 실행 결과 원본 |

---

## 1. 기능

### 필수 기능 (F2001 ~ F2012)

| 기능 | 내용 |
|---|---|
| 항목 메타데이터 적재·색인 (F2001·F2002) | Genius 곡 정보를 곡당 텍스트 1개(제목·앨범·발매·프로듀서·작곡·샘플링 원곡·장르·설명 요약)로 만들어 `song_meta`에 색인. 청크 ID = 곡 ID라 다시 색인해도 중복 없음 |
| 외부 문서 수집·색인 (F2003~F2005) | 프롬프트 1이 위키백과 검색어를 뽑고, 프롬프트 2가 후보의 제목·요약만 보고 색인할 문서를 고른 뒤 본문과 원문 URL을 수집. 1,000자·200자 중복으로 나눠 `song_docs`에 색인 |
| 근거 기반 답변 (F2006~F2008) | LangGraph `retrieve` → `generate`. 선택 곡 메타는 항상 [근거 1], 문서는 그 곡으로 범위를 좁혀 Top-k 검색 후 병합·중복 제거. 근거에 없는 내용은 "문서에서 확인되지 않습니다." 답변에 인용된 근거만 제목·원문 링크·출처 유형과 함께 표시 |
| 곡 선택과 대화 (F2009) | 사이드바에서 아티스트 → 곡 선택, 곡별로 대화 기록 분리, 예시 질문 버튼 |
| 특화 기능: 샘플 트리 (F2010) | ↑ 이 곡이 가져다 쓴 원곡 / 선택 곡 / ↓ 이 곡을 가져다 쓴 곡을 펼치고, 관계마다 "어떻게 쓰였는지"를 근거 번호와 함께 설명. 원곡 재생 토글, 목록 밖 원곡은 즉석 수집 |
| 조건 기반 탐색 (F2011) | "Daft Punk를 샘플링한 곡", "James Brown을 샘플링한 90년대 힙합" 같은 자연어 조건 → 맞는 곡만 표시 → 누르면 그 곡 대화로 |
| 진행 상태·안내 (F2012) | 답변·샘플 트리·문서 수집 진행 상태, 수집 후 문서 제목 표시, API 키 누락·색인 없음·검색 결과 없음 안내 |

### 심화 기능 (선택)

| 기능 | 적용 |
|---|---|
| F2014 MMR 검색 | `config.yaml`의 `retrieve.mmr.enabled`로 켜고 끈다(후보 30 → 10). 같은 질문에서 MMR은 근거 문서 종류를 3종 → 6종으로 늘렸다. 기본값은 유사도 검색 ([설계문서 6장](RAG%20파이프라인%20설계문서.md#6-검색-설정-값과-선택-이유-configyaml)) |
| F2016 여러 문서 출처 결합 | 위키백과·Genius 곡 설명·Genius 아티스트 검증 주석(공식 해설)·Genius 커뮤니티 주석(커뮤니티 해석)·MusicBrainz를 함께 색인하고 근거 목록에 출처 종류를 구분. Genius 샘플 473개 중 121개를 MusicBrainz로 교차 확인 |
| F2013, F2015 | 선택하지 않음 |

### 추가 기능

메인 화면(통계·추천 곡·여러 곡이 가져다 쓴 원곡·LP판), 아티스트·앨범·프로듀서 화면, 제작 비하인드·크레딧 탭(한국어 번역), 곡 머리의 아티스트·앨범·프로듀서·샘플 링크, 원곡 발매일이 선택 곡보다 늦은 관계의 "⚠ 발매일 역전" 표시, 지나온 화면으로 돌아가기.

---

## 2. 실행 방법

### 2.1 준비

```bash
python -m venv .venv
```

```bash
.venv/Scripts/pip install -r requirements.txt
```

`.env.example`을 복사해 `.env`를 만들고 값을 넣습니다. `.env`는 저장소에 올라가지 않습니다.

| 변수 | 용도 |
|---|---|
| `GMS_API_KEY` | SSAFY GMS (임베딩·LLM). 없으면 앱이 안내 후 멈춤 |
| `GENIUS_ACCESS_TOKEN` | Genius API (곡 수집·즉석 추가). 없으면 수집 기능만 꺼짐 |
| `CONTACT_EMAIL` | 외부 API User-Agent에 넣을 연락처 (위키백과·MusicBrainz 요구) |

### 2.2 색인 만들기

곡 데이터(`data/songs.json`, `data/songs_added.json`)와 수집한 문서(`data/docs/`)는 저장소에 들어 있어 **색인만 만들면** 바로 실행할 수 있습니다(임베딩 호출만 일어남).

```bash
python scripts/index_song_meta.py
```

```bash
python scripts/index_song_docs.py
```

### 2.3 실행

```bash
streamlit run app.py
```

### 2.4 처음부터 다시 수집할 때 (선택)

API 응답 캐시(`data/cache/`)는 저장소에 없어 처음 실행하면 외부 호출이 일어납니다. 순서대로 실행합니다.

| 순서 | 스크립트 | 하는 일 |
|---|---|---|
| 1 | `scripts/collect_songs.py` | `config.yaml`의 아티스트별 인기곡 중 샘플링 관계가 있는 곡 → `data/songs.json` |
| 2 | `scripts/collect_musicbrainz.py` | MusicBrainz로 샘플링 관계 교차 확인, 원곡 아티스트 장르 |
| 3 | `scripts/collect_media.py` | YouTube 듣기 링크 |
| 4 | `scripts/collect_album_art.py`, `scripts/collect_interpolated_by.py` | 앨범 표지, '이 곡을 인터폴레이션한 곡' (새로 수집한 곡에는 1번에서 이미 들어감) |
| 5 | `scripts/index_song_meta.py` | `song_meta` 색인 |
| 6 | `scripts/collect_docs.py` | 곡마다 프롬프트 1·2로 위키백과 + Genius 설명·주석 + MusicBrainz 문서 수집 → `data/docs/` |
| 7 | `scripts/index_song_docs.py` | 청킹 → `song_docs` 색인 |

### 2.5 확인 도구

| 명령 | 내용 |
|---|---|
| `python scripts/ask.py --song 525 "이 곡이 샘플링한 원곡은 뭐야?"` | 화면 없이 질문, 답변과 인용 근거 출력 (`--top-k N`, `--mmr`, `--graph`, `--find 제목`) |
| `python scripts/verify.py` | 명세 4장 확인 항목 자동 검증 → `docs/verification_results.md`·`.json` |

---

## 3. 데이터 준비 및 색인 절차 요약

1. **곡 수집**: Genius에서 아티스트별 인기곡 최대 100곡 → 그 아티스트가 주 아티스트이고 샘플링 관계가 1개 이상인 곡만, 아티스트당 최대 12곡.
2. **관계 보강**: MusicBrainz 교차 확인(✔), 원곡 아티스트 장르, 이 곡을 샘플링·인터폴레이션한 곡(조회수 상위 5), 앨범 표지, YouTube 링크.
3. **`song_meta` 색인 (RAG 1)**: 곡당 텍스트 1개, ID = 곡 ID, 텍스트 해시가 같으면 재임베딩 생략.
4. **문서 수집**: 프롬프트 1 검색어(곡 자체·원곡 검색어는 항상) → 위키백과 후보(제목·요약) → 프롬프트 2 선별(곡 자체 문서는 항상) → 본문. Genius 곡 설명·주석, MusicBrainz 문서 추가. 모든 응답은 캐시.
5. **`song_docs` 색인 (RAG 2)**: 1,000자·200자 중복 청킹, ID = `곡 ID:문서 ID:순번`, 문서 제목·원문 URL·관련 곡·출처 유형·라이선스 저장.

설정값(청크 크기·중복, Top-k, MMR, 수집 개수)은 모두 `config.yaml`에 있습니다.

---

## 4. 데이터·문서 출처와 이용 조건

| 출처 | 쓰임 | 이용 조건 |
|---|---|---|
| [Genius API](https://docs.genius.com/) | 곡 메타데이터, 샘플링 관계, 크레딧, 곡 설명, 주석, 앨범아트, YouTube 링크 | Genius API 약관 — 비상업적 교육 목적으로 사용 |
| [위키백과](https://en.wikipedia.org/w/api.php) (영어·한국어) | 곡·원곡·앨범·아티스트 문서 본문 | CC BY-SA 4.0 (문서마다 원문 URL 표시) |
| [MusicBrainz](https://musicbrainz.org/doc/MusicBrainz_API) | 샘플링 관계 교차 확인, 원곡 아티스트 장르 태그 | CC0 (핵심 데이터) |
| YouTube | 곡 재생 (공식 임베드로만, 링크는 Genius가 제공) | YouTube 서비스 약관 |

- 문서마다 `license` 필드를 저장하고(`data/docs/{song_id}.json`), 화면 사이드바에도 출처를 표시합니다.
- **가사는 수집하지 않습니다.** Genius 응답의 가사 임베드·가사 위치 정보는 저장 전에 지우고, 답변에 따옴표로 들어간 가사로 보이는 구절은 "(가사 구절 생략)"으로 지웁니다.
- 외부 API 예절: 재시도 3회, 호출 간격(Genius 0.5초 · 위키백과 1초 · MusicBrainz 1.1초), 429 응답의 `Retry-After` 대기, User-Agent에 앱 이름과 연락처.

---

## 5. 데이터 한계

Genius는 사용자가 직접 입력하는 데이터라, 이 앱은 그 관계 정보를 그대로 받습니다. 확인된 사례와 대응은 다음과 같습니다.

| 사례 | 내용 | 대응 |
|---|---|---|
| Bad (Michael Jackson, 1987) → Ratchet (Key Glock, 2023) | Genius에 "Bad가 Ratchet을 인터폴레이션"으로 들어가 있다. 1987년 곡이 2023년 곡을 가져다 쓸 수 없으므로 관계 방향이 거꾸로 입력된 것으로 보인다 | 원곡이 선택 곡보다 늦게 발매된 관계(또는 이 곡을 가져다 쓴 곡이 더 먼저 나온 관계)에 "⚠ 발매일 역전" 표시 (19곡의 관계 22개) |
| Bad → Sunset Driver (Michael Jackson) | 1979~82년에 녹음된 미발표곡이 2004년 *The Ultimate Collection*으로 처음 발매됐다. 샘플링 자체는 말이 되지만 Genius가 이 곡을 *Off the Wall* 앨범으로 분류해 1979년 앨범 표지와 2004년 연도가 함께 나온다 | 같은 "⚠ 발매일 역전" 표시, 지우지 않음 |
| 공동 작업 곡 | Madlib의 곡은 Genius에서 Freddie Gibbs가 주 아티스트로 되어 있다 | 아티스트 화면은 Genius 주 아티스트 기준으로 나눔 (Madlib 곡은 Freddie Gibbs 화면에) |
| 장르 태그 누락 | 일부 원곡 아티스트(예: 소울 그룹 Natural Four)는 MusicBrainz 장르 태그가 없다 | 장르 조건 탐색에서 놓치거나 검증 기준표가 오답으로 셀 수 있음 ([검증 결과](검증%20결과.md) T16) |

그 밖에:
- 전체 디스코그래피가 아니라 **샘플링 관계가 있는 인기곡 위주**입니다(아티스트당 최대 12곡). 아티스트·앨범 화면도 수집된 곡만 보여 줍니다.
- WhoSampled는 공개 API가 없고 약관이 자동 수집을 금지해 쓰지 않았습니다. 공개 데이터 중에서는 MusicBrainz(CC0)로 교차 확인합니다.
- 가사 인용 필터는 따옴표 안의 여러 단어를 가사로 보고 지우므로, 곡명이나 인터뷰 인용이 함께 지워지는 경우가 있습니다.

---

## 6. 프로젝트 구조

```
README.md                   프로젝트 개요·실행 방법 (이 문서)
요구사항 정의서.md           도메인 선택 근거, 요구사항 표
RAG 파이프라인 설계문서.md    컬렉션·수집·검색·프롬프트·근거 표시 설계
검증 결과.md                 요구사항 대조표, 테스트 결과표, 제출 전 점검
셀프 체크리스트.md           명세 4장 항목별 셀프·상호 점검, 화면 캡처 목록
app.py                      Streamlit 화면 (메인·곡·아티스트·앨범·프로듀서, 대화·샘플 트리·비하인드)
config.yaml                 수집·청킹·검색 설정
requirements.txt            필수 라이브러리 (명세 버전)
src/
  collect/                  데이터 준비 — Genius·위키백과·MusicBrainz 클라이언트, 곡 레코드, 문서 수집 (도메인 의존)
  store/                    Vector Store — Chroma 컬렉션, 청킹·색인, 곡 목록
  rag/                      RAG — LangGraph 그래프, 프롬프트 3개, 근거 병합·인용, 가사 인용 제거
  service/                  서비스 기능 — 샘플 트리, 조건 탐색, 즉석 수집, 비하인드·번역, 아티스트·홈 집계
  ui/theme.py               화면 디자인 (HTML·CSS)
scripts/                    수집·색인·검증 스크립트
data/                       songs.json, songs_added.json, docs/ (수집한 문서), musicbrainz.json
docs/                       테스트 결과표(자동 생성), 화면 캡처(screenshots/), 단계별 작업 기록
```
