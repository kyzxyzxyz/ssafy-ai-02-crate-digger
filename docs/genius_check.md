# Genius API 샘플링 데이터 검증 (작업 순서 1)

- 실행일: 2026-10-21
- 스크립트: `scripts/test_genius.py` (원본 요약: `docs/genius_check.json`)
- 결론: **도메인 유지 가능.** `/songs/{id}`의 `song_relationships`에 샘플링 관계가 양방향으로 온다.

## 확인 결과

| 곡 (Genius id) | 프로듀서 | samples | sampled_in | 설명 길이 |
|---|---|---|---|---|
| Stronger - Kanye West (525) | Kanye West, Mike Dean, Timbaland | Harder Better Faster Stronger - Daft Punk, Cola Bottle Baby - Edwin Birdsong | 32 | 350 |
| Gold Digger - Kanye West (1267) | Kanye West, Jon Brion | I've Got a Woman - Ray Charles 외 2 | 26 | 705 |
| Hotline Bling - Drake (2263723) | Nineteen85 | Why Can't We Live Together - Timmy Thomas | 30 | 1242 |
| Harder Better Faster Stronger - Daft Punk (113105) | Daft Punk | Cola Bottle Baby - Edwin Birdsong | 82 (Stronger 포함) | 869 |
| Fan - 에픽하이 (493513) | TABLO | 없음 | 1 | 0 |

- 역방향 확인: Daft Punk 원곡(113105)의 `sampled_in`에 `Stronger - Kanye West`가 있다 → 샘플 트리(F2010)의 ↑/↓를 양쪽에서 만들 수 있다.
- `relationship_type` 실제 값: `samples`, `sampled_in`, `interpolates`, `interpolated_by`, `covered_by`, `remixed_by`, `performed_live_as`, `translations` (빈 배열인 유형도 응답에 포함됨).
- 관계 목록 안의 곡 객체에도 `stats.pageviews`, `release_date_for_display`, `primary_artist`가 있어서 추가 호출 없이 정렬·필터가 가능하다.
- `producer_artists`, `writer_artists`, `album`, `release_date_for_display`, `description`(`text_format=plain`)이 크레딧·메타 텍스트로 바로 쓸 수 있는 수준이다.

## 다음 단계(2번)에 반영할 점

1. **`sampled_in` 잡음**: 아마추어 업로드가 다수 섞여 있다(Stronger 32건 중 대부분이 무명). 샘플 트리 ↓ 표시는 `stats.pageviews` 상위 N개로 자른다.
2. **번역·라이브 문서 제외**: `translations`, `performed_live_as`는 쓰지 않는다. 같은 아티스트의 데모·인스트루멘털(예: Gold Digger의 `samples`에 있는 `Gold Digger (Instrumental)`)도 원곡에서 뺀다.
3. **곡 매칭**: 검색 결과에는 라이브 메들리 같은 변형이 섞인다. 구두점을 무시한 정확한 제목 일치를 먼저 확인하도록 고쳤다(처음에는 `Around the World / Harder, Better, Faster, Stronger`(Alive 2007)가 잘못 매칭됨).
4. **한국 곡은 데이터가 적다**: 에픽하이 Fan은 `samples`가 없고 설명도 비어 있다. 한국 아티스트는 1~2명만 넣고, 수집 시 `samples`가 1개 이상인 곡만 남기는 필터가 꼭 필요하다.
5. **가사 미저장 확인**: 캐시 저장 전에 `embed_content`를 제거한다. 캐시 11개 파일 모두 이 필드가 없음을 확인했다.
