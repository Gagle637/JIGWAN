# 설치와 운영

처음 켜는 방법은 [README](../README.md#실행-방법)에 있다. 여기에는 데이터를 채우고, 지역을 더하고, 정기 작업을
켜는 방법을 적는다. 고장처럼 보이지만 아닌 것들은 [특이사항](notes.md)에 있다.

## 1. 환경 변수

`.env.example`을 `.env`로 복사하고 값을 채운다. 항목마다 설명은 `.env.example`에 있다.

| 값 | 쓰는 곳 | 없으면 |
| --- | --- | --- |
| `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `POSTGRES_*` | 서버, 로그인, DB | 켜지지 않는다 |
| `CDSE_S3_ACCESS_KEY`, `CDSE_S3_SECRET_KEY` | 위성 장면 내려받기 | 위성 결과를 만들 수 없다 |
| `DATA_GO_KR_API_KEY` | 실거래 수집 | 실거래를 받을 수 없다 |
| `SAFEMAP_API_KEY`, `CRIME_FEATURE_CAP`, `CRIME_DATA_PERIOD` | 범죄 발생 밀도 수집 | 범죄 수집이 시작 전에 멈춘다 |

## 2. 리포트를 쓰는 모델(Ollama)

기본은 호스트 컴퓨터에서 돌리는 Ollama의 `gpt-oss:20b`이다.

```bash
ollama pull gpt-oss:20b
```

- `:cloud`가 붙은 모델(`gpt-oss:20b-cloud` 등)은 쓰지 않는다. 요청이 내 컴퓨터가 아니라 Ollama 클라우드로 나간다.
- `OLLAMA_CONTEXT_LENGTH`를 16384 이상으로 둔다. 기본값 4096이면 에러 없이 앞부분이 잘린다.
- CPU로 돌리면 리포트 하나에 몇 분 걸릴 수 있다. 제한 시간은 `LLM_TIMEOUT_SECONDS`(기본 480초)로 바꾼다.
- NVIDIA GPU가 있으면 vLLM으로 바꿀 수 있다. `docker compose --profile llm up -d vllm`으로 켜고, `.env`의
  `LLM_BASE_URL`과 `LLM_MODEL`을 바꾼다.

## 3. 기반 데이터 적재(1회)

원본 파일은 `data/raw/`에 받아 둔다(git 제외). 국가공간정보포털 `AL_D001_00`(전국 행정경계)은
바깥 zip 안에 레벨별 zip(SIG=시군구, EMD=법정동)이 중첩돼 있는데, `load_regions`가 그 구조를
그대로 읽는다(안쪽까지 따로 풀 필요 없음). `--source-srid`는 생략하면 `.prj`에서 자동으로
읽는다. `sigungu` → `bjd` 순으로 먼저 실행하고, `sido`는 파일 없이 마지막에 실행한다(이미
적재된 시군구를 union해서 만든다 — 시도 경계 원본 파일이 따로 없어도 된다).

```bash
docker compose exec api python manage.py load_regions data/raw/AL_D001_00_20261009.zip --level sigungu
docker compose exec api python manage.py load_regions data/raw/AL_D001_00_20261009.zip --level bjd
docker compose exec api python manage.py load_regions --level sido   # path 없이, sigungu를 union
docker compose exec api python manage.py load_buildings   # data/raw/AL_D010_30_*.zip 중 최신 파일을 자동으로 찾음
docker compose exec api python manage.py seed_map_layers
docker compose exec api python manage.py probe_crime_feature_cap   # .env의 CRIME_FEATURE_CAP·CRIME_DATA_PERIOD 채운 뒤 재시작
```

생활안전지도 범죄주의구간은 연 1회 갱신된다. `CRIME_DATA_PERIOD`는 "수집한 시점"이 아니라
원본 데이터가 실제로 다루는 기간이므로, 원본이 갱신되면(보통 연초) 생활안전지도에서 데이터
기준 기간을 확인해 `.env`의 `CRIME_DATA_PERIOD`를 그 기간으로 바꾸고 컨테이너를 재시작한
뒤(`docker compose up -d api beat worker-io worker-cpu worker-gpu`) `safety_sync`를 다시
돌린다. 원본이 안 바뀌었다면(연중 재실행) 같은 기간이 다시 올 뿐이므로 재수집할 필요는 없다.

학교와 초등학교 통학구역은 전국을 한 번에 적재한다. 파일 세 개(위치, 통학구역, 학구도 연계)를 `data/raw/`에
함께 받아 두고, 먼저 미리보기로 건수를 확인한다.

```bash
docker compose exec api python manage.py load_schools --dry-run
docker compose exec api python manage.py load_schools
```

## 4. 초기 적재(백필)

```bash
docker compose exec api python manage.py backfill --dry-run   # 용량 추정만
docker compose exec api python manage.py backfill             # 13개 계절 + 공공데이터
```
계절 단위로 멱등이라 중간에 끊겨도 같은 명령을 다시 실행하면 이미 게시된 계절은 건너뛰고
안 끝난 계절부터 이어서 진행한다. 백필이 끝나면 spec 4장 완료 기준(샘플 건물 20곳에서
insight가 2초 안에 응답)을 다음으로 확인한다.

장마철 여름 계절은 구름 때문에 장면 자체가 비어 있을 수 있다(실측 확인: 대전 2026-summer가
`SATELLITE_MAX_CLOUD_PCT` 기본값 30일 때 장면 22개 중 2개만 통과해 최소 관측 수(3회) 기준에
못 미쳐 합성 전체가 nodata로 나온 적 있음 — 70으로 올려 해결). `eo:cloud_cover`는 타일
전체(약 110km) 기준이라 대전 위가 맑아도 걸러질 수 있으므로, 실제 구름 화소 제외는 장면
안에서 SCL로 픽셀 단위로 하고 이 값은 너그럽게 둔다. 그래도 어떤 계절이 유효 비율 10%
미만으로 남으면(비구름 요인 포함) `raster_product.is_published`가 false로 남고, 그 계절은
`insight`에서 `green`·`change`가 `null`로 빠진다 — 오류가 아니라 데이터 부족이다.

```bash
docker compose exec api python manage.py measure_insight_latency --count 20
```

## 5. 지역 추가(대전 외 다른 시도)

위 3·4번은 대전(시도 코드 30) 기준이다. 다른 시도를 추가로
서비스하려면 `areas` 관리 명령을 쓴다 — Git Bash/WSL/맥/리눅스는 `scripts/areas.sh`,
Windows PowerShell은 `scripts/areas.ps1`을 쓴다(둘 다 같은 동작).

```bash
./scripts/areas.sh                            # 대화형 메뉴(지역 목록 → 번호 선택 → 적재 안내)
./scripts/areas.sh list                       # 등록된 지역 + grid/활성화 여부
./scripts/areas.sh status                     # 지역별 단계 진행 상황(경계·건물·실거래·위성·범죄)
./scripts/areas.sh available                  # 추가 가능한 지역(AL_D001_00 zip 기준)
./scripts/areas.sh add 36                     # 세종을 비활성 상태로 등록(실제 수집은 안 함)
./scripts/areas.sh sync --area 36 --dry-run   # 할 일/이미 끝난 일만 확인(아무것도 안 바꿈)
./scripts/areas.sh sync --area 36             # 경계→건물→실거래→위성→범죄 순으로 실행
```

```powershell
.\scripts\areas.ps1
.\scripts\areas.ps1 sync --area 36 --dry-run
.\scripts\areas.ps1 sync --area 36
```

`sync`는 완료 여부를 실제 데이터로 판단한다(이미 끝난 단계는 건너뜀) — 중간에 끊겨도 같은
명령을 다시 실행하면 안 끝난 단계부터 이어서 진행한다(위성은 계절 단위로 이어하기, 실거래는
달 단위로 이어하기). 원본 파일(`AL_D001_00_*`, `AL_D010_{시도}_*`)이 없으면 어디서 받는지
안내만 하고 그 단계를 건너뛴다. 경계·건물 적재가 모두 끝나면 그 지역은 자동으로
활성화(`enabled=True`)된다.

위성 13계절 백필은 오래 걸릴 수 있다(CDSE 다운로드·합성 포함). SSH 연결이 끊겨도 계속
돌도록, 컨테이너 안에서 분리 실행(`docker compose exec -d`)하고 로그는 파일로 남길 수 있다:

```bash
./scripts/areas.sh sync --area 36 --background   # 컨테이너 안에서 분리 실행
./scripts/areas.sh logs 36                        # 진행 상황(로그) 확인, tail -f
```

```powershell
.\scripts\areas.ps1 sync --area 36 --background
.\scripts\areas.ps1 logs 36
```

대화형 메뉴(`./scripts/areas.sh` 인자 없이 실행)에서도 지역을 고른 뒤 "지금 실행"이 아니라
"백그라운드 실행"을 선택하면 위 명령을 그대로 안내해 준다.

## 6. 정기 작업

등록해야만 돈다. 개발 환경에서는 실거래 수집만 켜 둔다. 켜기 전에 빈 기간부터 채우는 순서는
[특이사항 2번](notes.md)에 있다.

```bash
docker compose exec api python manage.py seed_trade_schedule      # 실거래 수집, 매일 04:00
docker compose exec api python manage.py seed_collect_schedule    # 위성 수집, 5일마다 02:00
docker compose exec api python manage.py seed_season_schedule     # 계절이 끝나고 15일 뒤(1년에 4번)
docker compose exec api python manage.py seed_safety_schedule     # 범죄 발생 밀도, 매년 1월 첫째 주
```

정리 작업(`seed_cleanup_schedule`)은 **실제 파일을 지운다.** 위 명령과 함께 켜지 말고, 먼저
`cleanup_scene_cogs`를 미리보기로 실행해 지울 것이 맞는지 확인한 뒤 따로 등록한다.

## 7. 데모 모드

`.env`의 `DEMO_MODE=True`는 정해 둔 건물을 GPU와 외부 API 없이 보여 준다. 지금 고정 데이터
(`demo/fixtures/demo_snapshots.json`)의 건물 번호는 가짜라서, 실제로 적재한 건물의 PNU로 바꾸기 전에는 켜도
효과가 없다.

## 8. 테스트

```bash
docker compose exec api pytest
```
