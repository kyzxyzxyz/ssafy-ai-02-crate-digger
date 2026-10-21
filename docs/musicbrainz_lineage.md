# MusicBrainz 교차 검증과 샘플 트리 보강 (추가 작업)

- 작업일: 2026-10-21
- 실행 순서: `python scripts/collect_musicbrainz.py` → `python scripts/index_song_meta.py` → `python scripts/collect_docs.py --force` → `python scripts/index_song_docs.py`
- 코드: `src/collect/musicbrainz.py`, `scripts/collect_musicbrainz.py`, `src/collect/docs.py`(관계 곡 문서·MusicBrainz 문서), `src/service/lineage.py`, `app.py`

## 1. MusicBrainz 교차 검증 (F2016 강화)

### 흐름

1. 곡 검색: `GET /ws/2/recording?query=recording:"제목" AND artist:"아티스트"` → 제목·아티스트가 맞고 리믹스·라이브가 아닌 녹음만.
2. 같은 곡의 녹음이 여러 개라(Stronger만 5개 이상) 실린 음반이 많은 순으로 최대 3개를 조회: `GET /ws/2/recording/{mbid}?inc=recording-rels+artist-credits`.
3. `type = "samples material"` 관계에서 `direction = forward`는 "이 곡이 샘플링", `backward`는 "이 곡을 샘플링". 샘플링 관계가 있는 녹음을 찾으면 멈춘다.
4. Genius `samples`·`interpolates`와 제목·아티스트로 맞춰 `mb_verified`를 붙이고, MusicBrainz에만 있는 샘플은 `mb_only_samples`로 따로 둔다.
5. 샘플링 원곡 아티스트 장르: `GET /ws/2/artist?query=artist:"이름"`의 태그. 아래 두 규칙으로 잡음을 거른다.
   - 같은 이름의 아티스트가 여럿이면 붙이지 않는다. 예: 펑크 그룹 Thunder and Lightning이 메탈 밴드와 섞여 "power metal"로 붙던 문제.
   - 여러 아티스트에 공통으로 쓰인 태그만 남기고, "death by murder"·"server name" 같은 비장르 태그는 제외 목록으로 뺀다.

API 예절(NF2006): 호출 간격 1.1초, 재시도, `Retry-After`, User-Agent에 앱 이름과 연락처. 응답은 `data/cache/musicbrainz/`에 캐시한다. 결과는 `data/musicbrainz.json`에 저장되고, `collect_songs.py`가 `songs.json`을 다시 쓸 때 자동으로 다시 입힌다.

### 결과

| 항목 | 값 |
|---|---|
| MusicBrainz에서 녹음을 찾은 곡 | 154 / 166 |
| Genius 샘플 중 MusicBrainz에도 기록된 것 | 118 / 439 (27%) |
| MusicBrainz에만 있는 샘플 | 34 |
| 장르 태그가 붙은 샘플링 원곡 | 291 / 439 |
| 원곡 장르 상위 | hip hop 74, soul 60, funk 48, jazz 40, rock 37, pop 34 |

아티스트별로는 Madlib(12/17)·Beastie Boys(16/60)·Daft Punk(15/36)이 교차 확인이 많고, Dr. Dre(0/18)·에픽하이(0/15)·다이나믹 듀오(0/4)는 MusicBrainz에 샘플링 기록이 없다.

### 반영 위치

- **song_meta 텍스트**에 교차 확인 여부와 원곡 장르를 넣었다. 예: `샘플링: Harder Better Faster Stronger - Daft Punk [MusicBrainz 교차 확인, 원곡 장르 electronic/house/french house]`. 장르가 없으면 `[원곡 장르 정보 없음]`으로 표시한다.
  → 조건 탐색 "소울 아티스트의 곡을 샘플링한 한국 힙합"을 데이터로 답한다. 정답 3곡이고 오답은 0이다. 이전에는 모델이 아티스트 이름으로 장르를 짐작해 오답 1곡이 섞였다.
- **song_docs**에 곡마다 "MusicBrainz 샘플링 관계 교차 확인" 문서를 추가했다(`source_type: musicbrainz`, CC0). 근거 목록에는 "MusicBrainz 교차 확인 (CC0)"으로 표시된다.
- **화면**: 곡 머리의 샘플링 원곡에 ✔ 표시를 붙였다. 샘플 트리 카드에는 "✔ Genius·MusicBrainz 교차 확인" 배지와 원곡 아티스트 장르를 붙이고, MusicBrainz에만 있는 샘플은 별도 카드로 보여 준다.

## 2. 샘플 트리 빈칸 줄이기 (F2010 보강)

### 문제

Stronger 샘플 트리에서 관계 7개 중 6개가 "관계만 확인되며 사용 방식은 문서에서 확인되지 않습니다"였다. 원인은 두 가지였다.

1. 쓰임새 근거가 될 관계 곡의 문서가 색인에 없었다. 샘플링 원곡 3곡의 Genius 설명만 수집하고 있었다.
2. 유사도 검색만으로는 관계 곡 문서가 상위에 오지 않았다.

### 해결

1. **관계 곡 문서 수집**: 인터폴레이션 원곡(최대 3)과 "이 곡을 샘플링한 곡"(최대 5)의 Genius 설명도 선택 곡 문서로 수집한다(`docs.max_interp_docs`, `docs.max_sampled_in_docs`). 관계 곡 884개를 캐시에 받았고, `song_docs`는 7,150 → 7,746청크가 됐다(Genius 곡 설명 381 → 809, MusicBrainz 159).
2. **관계 곡 문서는 검색 없이 포함**: 샘플 트리를 만들 때 관계마다 `doc_id = genius-song-{관계 곡 id}` 청크를 바로 가져오고, MusicBrainz 문서도 함께 넣는다.
3. **샘플 트리 프롬프트 보강**: 직접적인 쓰임새는 없어도 관계의 성격(간접 샘플링, 메들리·매시업)이 근거에 나오면 쓰게 했다. "관계만 확인" 문장에는 메타데이터 근거만 붙여 무관한 근거 번호가 붙지 않게 했다.
4. **근거 없는 설명 차단(코드)**: 근거 번호가 하나도 없는 설명(예: "멜로디나 가사 일부를 인터폴레이션했다")은 짐작일 수 있어 "관계만 확인" 문구로 바꾼다.
5. **정렬**: 설명이 있는 관계를 먼저 보여 준다. ↓ 목록은 그다음 조회수 순이다.

### 결과 (6곡: Stronger, Gold Digger, Bound 2, Nuthin' But A 'G' Thang, Hotline Bling, Da Funk)

| | 쓰임새·성격 설명이 있는 관계 | "관계만 확인"인데 근거가 3개 이상 붙은 관계 |
|---|---|---|
| 이전 | 21 / 45 | 있음 (예: Cola Bottle Baby에 [근거 1][근거 6][근거 9]) |
| 이후 | 28 / 45 | 0 |

남은 빈칸은 대부분 문서 자체에 정보가 없는 경우다. 예: History of Rap 3·TOUCH THE SKY는 Genius 설명이 비어 있고, Keep the Receipt·SexyBack 설명에는 Stronger 언급이 없다.

## 3. 검증 중 발견한 문제와 해결

1. **조건 탐색 비결정적 누락**: 후보 29곡을 한 번에 넘기면 "Mike Dean이 프로듀싱한 곡" 10곡 중 1곡을 가끔 빠뜨렸다. 선별을 10곡씩 나눠 하도록 바꿨다(`search.select_batch`).
2. **장르 짐작**: 장르 태그가 없는 Natural Four를 모델이 "소울 아티스트"로 짐작했다. 메타 텍스트에 "원곡 장르 정보 없음"을 명시하고, 선별 프롬프트에 "표기가 없으면 짐작하지 않는다"는 규칙을 넣었다.
3. **동명 아티스트 장르 오염**: 위 1-5 참고.
