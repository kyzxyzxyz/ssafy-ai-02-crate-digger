# 곡 데이터 수집 결과 (작업 순서 2)

- 실행일: 2026-10-21
- 실행: `python scripts/collect_songs.py` (설정: `config.yaml`의 `collect`)
- 결과: `data/songs.json` **177곡** (목표 100건 이상 충족). 아티스트별 163곡 + 대표 예시 곡 2곡(`include_songs`, 아래 참고) + 이후 추가한 The Weeknd 12곡(`collect_songs.py --append "The Weeknd"`). 화면에서 즉석 추가한 6곡(`songs_added.json`)까지 합치면 183곡

## 수집 흐름

1. `config.yaml`의 아티스트 이름 → Genius `/search`로 아티스트 id 찾기. 이름은 대소문자·구두점·악센트를 무시하고 비교한다(Genius 표기 `JAŸ-Z`, `EPIK HIGH (에픽하이)` 대응).
2. `/artists/{id}/songs?sort=popularity` 2페이지(최대 100곡) → 해당 아티스트가 **주 아티스트**인 곡만, 제목 괄호에 live/remix/demo/instrumental/edit/version/mix가 있는 변형은 제외.
3. 인기순으로 `/songs/{id}` 상세 조회 → `samples`가 1개 이상인 곡만 채택, 아티스트당 최대 12곡. 여러 아티스트에 걸친 곡(예: Niggas in Paris)은 먼저 나온 아티스트로 한 번만 저장.
4. 모든 응답은 `data/cache/genius/`에 캐시되어 재실행 시 다시 호출하지 않는다(NF2002). 호출 간격 0.5초, 재시도 3회, 연락처가 들어간 User-Agent(NF2006).

## 아티스트별 채택 수

| 아티스트 | 장르 | 인기곡 후보 | 채택 |
|---|---|---|---|
| Kanye West | 힙합 | 73 | 12 (+ 대표곡 2) |
| Daft Punk | 일렉트로닉 | 67 | 12 |
| J Dilla | 힙합 | 12 | 12 |
| Kendrick Lamar | 힙합 | 75 | 12 |
| Drake | 힙합 | 71 | 12 |
| JAY-Z | 힙합 | 52 | 12 |
| The Notorious B.I.G. | 힙합 | 45 | 12 |
| A Tribe Called Quest | 힙합 | 82 | 12 |
| Beastie Boys | 힙합 | 97 | 12 |
| Dr. Dre | 힙합 | 12 | 7 |
| The Avalanches | 일렉트로닉 | 81 | 12 |
| Fatboy Slim | 일렉트로닉 | 47 | 12 |
| Madlib | 힙합 | 42 | 12 |
| 에픽하이 | 한국 힙합 | 98 | 9 |
| 다이나믹 듀오 | 한국 힙합 | 64 | 3 |

- 곡당 샘플링 원곡 평균 2.66개, 발매연도 1986~2024.
- Genius 설명이 있는 곡 152/163, 샘플 트리 ↓(`sampled_in`, 조회수 5000 이상 상위 5개)가 있는 곡 94/163.
- J Dilla와 Dr. Dre는 인기곡 대부분이 피처링 참여곡이라 주 아티스트 후보가 12곡뿐이었다.
- 한국 곡은 Genius 샘플링 데이터가 적어서 두 팀 합쳐 12곡이다.

## 레코드 필드 (`data/songs.json`)

`id`(Genius song id, `song_meta` 청크 ID로 사용), `title`, `artist`, `featured_artists`, `full_title`, `url`, `youtube_url`(듣기 링크, 아래 참고), `album`, `release_date`, `release_year`, `genre`(아티스트 단위 지정, Genius는 장르를 주지 않음), `seed_artist`, `language`, `producers`, `writers`, `credits`(Genius 커스텀 크레딧: 믹싱·레이블·보컬 샘플 등), `recording_location`, `pageviews`, `description`(Genius 곡 설명 plain text), `samples` / `interpolates` / `sampled_in`(각 `id, title, artist, url, release_year, pageviews, youtube_url`), `source`, `collected_at`.

`youtube_url`은 Genius 곡 상세 응답의 `media` 목록 중 `provider: youtube` 영상 주소다(Genius API 약관 범위, 영상은 YouTube 공식 임베드로만 재생). `python scripts/collect_media.py`로 곡과 관계 곡에 채운다: 대상 1,210건(고유 곡 1,104개) 중 1,128건에 링크가 있고, 곡 목록 183곡은 모두 링크가 있다. 응답은 `data/cache/genius/`에 캐시되어 다시 실행해도 호출하지 않는다.

가사는 저장하지 않는다. 곡 상세 응답의 가사 임베드 필드(`embed_content`)는 캐시 단계에서 제거한다.

## 알려진 한계

- 발매일이 연도만 있는 4곡(Da Funk, Ch-Check It Out, The Divine Chord, Demons)은 처음에 `release_year`가 비어 있었다. 6번 작업에서 `release_date_for_display`에서도 연도를 읽도록 고쳐 모두 채움.
- 같은 아티스트 곡 샘플링 12건(예: The Next Episode ← Nuthin' But A 'G' Thang)은 실제 자기 샘플링이라 남겨 두었다. 같은 곡의 변형 버전(인스트루멘털 등)만 제외한다.
- 설명·크레딧 일부에 `\xa0`(줄바꿈 없는 공백)이 남아 있다. `song_meta` 텍스트를 만들 때 공백으로 정규화한다.
- 대표 예시 곡: Stronger(Kanye 인기곡 37위)가 아티스트당 12곡 제한에 걸려 빠졌던 것을 3번 작업에서 발견했다. `collect.include_songs`에 넣은 곡(Stronger, POWER, Hotline Bling)은 제한과 관계없이 채택한다. Hotline Bling은 이미 포함되어 있었다.
