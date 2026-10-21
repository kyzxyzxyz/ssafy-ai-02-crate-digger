# song_meta 컬렉션 색인 결과 (작업 순서 3)

- 실행일: 2026-10-21
- 실행: `python scripts/index_song_meta.py` (`--dry-run`이면 임베딩 호출 없이 텍스트만 확인)
- 결과: `chroma_db/`의 `song_meta` 컬렉션 **165건** (곡 1건 = 텍스트 1개)

## 설계

| 항목 | 값 | 근거 |
|---|---|---|
| 청크 ID | Genius song id | 재색인해도 같은 곡은 덮어쓰기(upsert)되어 중복 없음 |
| 임베딩 | `text-embedding-3-small` (SSAFY GMS) | `config.yaml`의 `llm` |
| 거리 | cosine | `collection_metadata={"hnsw:space": "cosine"}` |
| 설명 요약 | Genius 설명 앞 300자, 문장 단위로 자름 | `config.yaml`의 `meta.description_chars` |
| 재색인 | 텍스트 SHA-1(`text_hash`)이 같으면 임베딩 생략 | NF2002. 대표곡 2건 추가 시 2건만 임베딩, 163건 생략 확인 |

텍스트 형식 (`src/collect/songs.py`의 `meta_text`):

```
Niggas in Paris by JAŸ-Z & Kanye West | 앨범: Watch the Throne | 발매: 2011 | 프로듀서: ... | 작곡: ...
| 샘플링: Baptizing Scene - Reverend W.A. Donaldson | 인터폴레이션: Victory - Diddy
| 이 곡을 샘플링한 곡: The One - Kanye West, ... | 장르: 힙합 | 설명 요약: ...
```

- 첫 부분은 `full_title`을 쓴다. 공동 주 아티스트·피처링이 빠지지 않게 하기 위해서다(`title - artist`로 만들면 Niggas in Paris에서 Kanye West가 빠짐).
- 텍스트 길이: 최소 154 / 중앙 606 / 최대 1202자.

메타데이터: `song_id, song_title, artist, album, release_year, genre, producers, sample_artists, url, source_type(song_meta), text_hash`. Chroma 메타데이터는 스칼라만 받으므로 목록은 쉼표로 합쳤다.

## 검색 점검: 원곡 아티스트로 찾는 질의

| 질의 | 정답 곡 수 | 유사도 top5 | 유사도 top20 | 키워드 일치(`$contains`) |
|---|---|---|---|---|
| Daft Punk를 샘플링한 곡 | 1 (Stronger) | 0 | 1 | 13건 중 정답 1 |
| Ray Charles 원곡을 쓴 곡 | 1 (Gold Digger) | 1 | 1 | 2건 중 정답 1 |
| James Brown을 샘플링한 곡 | 9 | 1 | 2 | 10건 중 정답 9 |
| King Crimson을 샘플링한 곡 | 1 (POWER) | 1 | 1 | 1건 중 정답 1 |

- **유사도 검색만으로는 원곡 아티스트 조건을 잘 못 찾는다.** "Daft Punk를 샘플링한 곡"은 Daft Punk 자신의 곡이 상위에 오고, James Brown 샘플링 곡은 9곡 중 top20에 2곡뿐이다. 임베딩이 "누가 누구를 샘플링했는지" 방향을 구분하지 못한다.
- **키워드 일치는 정답을 거의 다 잡지만 잡음이 섞인다.** Daft Punk 13건 중 12건은 Daft Punk 자신의 곡이다.
- → **F2011 조건 탐색 설계에 반영**: ① LLM이 조건에서 아티스트·곡 이름을 뽑음 → ② `$contains` 키워드 후보 + 유사도 top-k 후보를 합침 → ③ 후보 선별 LLM이 "샘플링 원곡 쪽에 그 이름이 있는가"를 판정. 원곡 방향 판정은 메타데이터 `sample_artists`로 먼저 걸러도 된다.

## 데이터 보완

점검 중에 CLAUDE.md의 대표 예시인 Stronger가 데이터에 없다는 것을 발견했다(Kanye 인기곡 37위라 아티스트당 12곡 제한에 걸림). `config.yaml`에 `collect.include_songs`를 추가해 대표 예시 곡(Stronger, POWER, Hotline Bling)은 제한과 관계없이 넣도록 했다. 수집 결과는 163 → 165곡.
