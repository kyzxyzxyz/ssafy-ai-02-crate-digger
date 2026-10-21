# 외부 문서 수집과 song_docs 색인 결과 (작업 순서 4)

- 실행일: 2026-10-21
- 실행: `python scripts/collect_docs.py` → `python scripts/index_song_docs.py`
- 결과: 165곡 전부 수집(실패 0), `song_docs` 컬렉션 **7,145청크** (chunk_size 1000, overlap 200)

## 수집 흐름 (곡 1건)

```
songs.json 레코드
 ├─ 프롬프트 1 (검색어 추출, src/rag/prompts.py QUERY_*) → 영어 검색어 JSON 배열
 │    + 코드가 항상 추가: "곡명 아티스트 song", 샘플링 원곡마다 "원곡명 원곡아티스트 song"
 ├─ 위키백과 검색 (검색어당 후보 5개, 제목 + 도입부 3문장) — 한국 곡은 한국어 위키도 검색
 ├─ 프롬프트 2 (후보 선별, SELECT_*) → [{"id", "relation"}]
 │    + 코드 규칙: 제목이 곡명과 맞고 아티스트가 나오는 후보는 무조건 self로 포함
 │                LLM이 self로 붙였어도 제목이 곡명과 다르면 artist/other로 낮춤
 ├─ 위키 본문: self는 길이 제한 없이 전부, sample은 15,000자, 그 밖은 도입부 + 곡 언급 문단 5,000자
 │    (참고문헌·차트·인증 등 꼬리 섹션은 제거)
 └─ Genius: 곡 설명(self), 샘플링 원곡 설명(최대 3곡), 검토 통과 주석(추천수 순 최대 20개)
→ data/docs/{song_id}.json (검색어, 후보 전체와 선별 여부, 문서 본문·출처·라이선스)
```

- 곡 자체 문서 우선(F2004): Genius 곡 설명과 위키 self 문서는 선별·개수·길이 제한을 받지 않는다.
- 캐시(NF2002): 위키 검색·본문, Genius 응답, LLM 응답(프롬프트+입력 해시)을 `data/cache/`에 저장. 수집한 검색어 목록은 `data/collected_queries.json`(749개). 이미 수집한 곡은 건너뛰고, `--force`로 다시 돌려도 외부 호출 없이 캐시로 끝난다.
- API 예절(NF2006): 위키백과 호출 간격 1초, 429면 `Retry-After`만큼 대기 후 재시도, User-Agent에 앱 이름과 연락처. 연락처가 없으면 호출 전에 멈춘다.

## 수집 통계

| 항목 | 값 |
|---|---|
| 위키 후보 → 선별 | 3,860 → 601 (영어 592, 한국어 9) |
| 위키 문서 relation | self 121, sample 248, album 168, artist 27, other 26, producer 11 |
| 위키 self 문서가 있는 곡 | 114 / 165 |
| Genius 곡 설명 문서 | 283 (선택 곡 + 샘플링 원곡) |
| Genius 주석 | 1,986 (아티스트 검증 86, 커뮤니티 1,900) |

위키 self 문서가 없는 51곡은 대부분 J Dilla 비트 곡, The Avalanches·Freddie Gibbs & Madlib 수록곡, 한국 곡처럼 위키백과에 단독 문서가 없는 곡이다. 이 곡들은 Genius 설명·주석과 앨범 문서로 근거를 채운다.

## 청크와 메타데이터 (F2005)

- 분할: `RecursiveCharacterTextSplitter`, 구분자 우선순위 `## 섹션 → 빈 줄 → 줄 → 문장 → 공백`. 청크 앞에 `[문서 제목]` 줄을 붙여 검색 시 맥락을 준다.
- 청크 ID: `{song_id}:{doc_id}:{순번}`. doc_id는 `wiki-{lang}-{pageid}`, `genius-song-{id}`, `genius-ann-{주석 id}`. 같은 앨범 문서를 여러 곡이 수집해도 song_id가 달라 덮어쓰지 않는다.
- 메타데이터: `song_id, song_title, doc_title, url, doc_id, query, source_type(genius_song | genius_annotation | wikipedia), relation(self | sample | album | artist | producer | other), verified, lang, license, chunk_index, collected_at, text_hash`.
- `verified`: Genius 아티스트 검증 주석이면 True → 근거 표시에서 "Genius 공식 해설 / 커뮤니티 해석" 구분에 쓴다.
- 재색인: 텍스트 해시가 같으면 임베딩 생략, 문서가 줄어 남은 예전 청크는 삭제. 두 번째 실행 결과 `신규·변경 0, 유지 7145, 삭제 0`.

| 출처 유형 | 청크 수 |
|---|---|
| wikipedia | 4,573 |
| genius_annotation | 2,191 |
| genius_song | 381 |

## 검색 점검 (song_id 필터, Top-5)

| 곡 | 질문 | 상위 결과 |
|---|---|---|
| Stronger | 이 곡이 샘플링한 원곡은 뭐야? | 1위 Daft Punk 원곡 Genius 설명, 2~5위 Stronger 위키(작곡 섹션 포함) |
| Stronger | 프로듀서는 누구고 어떻게 만들어졌어? | 1위 **아티스트 검증 주석**(제작 비하인드), 4위 위키 믹싱 담당 문단 |
| Gold Digger | Ray Charles 노래 표절이라는데 사실이야? | 1~3위 원곡 I Got a Woman 문서, 4~5위 "interpolating ‘I Got a Woman’" 주석, 매니저 발언 주석 |
| So Far to Go | 이 곡이 샘플링한 원곡은 뭐야? | Genius 설명("remixed version of ‘Bye.’"), Isley Brothers 샘플 주석 |

한국어 질문으로 영어 문서를 검색해도 관련 청크가 상위에 온다. 샘플링 원곡 목록 자체는 `song_meta` 청크에 있으므로, retrieve 노드에서 선택 곡 메타 청크를 항상 함께 넣으면 답변에 필요한 근거가 갖춰진다.

## 겪은 문제와 해결

1. **위키백과 HTTP 429**: User-Agent에 연락처가 없어 차단됨 → `.env`의 `CONTACT_EMAIL`을 필수로 하고, `Retry-After` 대기 재시도와 호출 간격 1초 적용.
2. **후보 선별이 너무 보수적**: "목록 문서 제외" 규칙 때문에 표절 질문의 핵심인 "List of Kanye West samples and sampling disputes"와 앨범 문서가 빠짐 → 프롬프트 2에 "앨범 문서와 샘플링·저작권 분쟁 정리 문서는 고른다" 규칙 추가.
3. **LLM이 아티스트 문서를 self로 분류**: So Far to Go에서 J Dilla 아티스트 문서(21,000자)가 통째로 들어감 → 제목이 곡명과 맞을 때만 self 인정.
4. **self 문서 매칭 누락**: "Father Stretch My Hands, Pt. 1" ↔ 위키 "Father Stretch My Hands", "신발장 (Shoebox)" ↔ 한국어 위키 "신발장" → 괄호·파트 표기를 빼고 비교. 단 "Excursions" ↔ "Excursion"처럼 글자가 이어지는 경우는 제외.
5. **청크 ID 중복**: 같은 Genius 주석이 여러 referent에 붙어 있어 같은 doc_id가 두 번 생김 → 수집 단계에서 doc_id로 중복 제거.
6. **가사 노출 위험**: Genius 주석 URL 슬러그에 가사 구절이 들어 있음 → referent·주석의 `url`, `path`, `fragment`, `range`를 캐시 전에 제거하고 출처는 `https://genius.com/{주석 id}`로 저장.
