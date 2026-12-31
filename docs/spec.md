# 지관(地官) 기술 명세

Oct 16, 2026 · @준호

이 탭은 기획서의 ‘무엇을 왜’를 백엔드가 바로 구현할 수 있는 ‘어떻게’로 풀어 쓴다. 수치와 규칙은 구현에 반영된 값이다. 아직 구현하지 않은 항목은 그 자리에 ‘미구현’ 또는 ‘보류’로 적었다.

## 1. 착수 전 확정할 결정

아래 8개는 개발자가 임의로 정하면 안 되는 항목이었다. 지금은 모두 아래 값으로 확정해 구현했다.

| 결정 항목 | 확정값 | 영향받는 작업 |
| --- | --- | --- |
| 시범 지역 | 대전광역시 5개 구(확정) | 위성 타일 수, 백필 용량 |
| 위성 데이터 접근 방식 | STAC(pystac-client) 검색 + CDSE S3 다운로드(확정) | 수집 잡 구현, 저장 형식 |
| 좌표계 | 저장 EPSG:4326, 표출 EPSG:3857(확정). 미터 계산은 geography 형변환(3-0) | 모든 벡터 적재와 공간 쿼리, 반경 계산 |
| 계절 구간 | 봄 3–5월, 여름 6–8월, 가을 9–11월, 겨울 12–2월 | 합성 스케줄, 변화 감지 비교 쌍 |
| 리포트 생성 방식 | 요청 시 사용자별 생성(기본 템플릿 → 맞춤 프롬프트), 건물당 여러 개 보관 | LLM 서버 기동(기본 로컬 Ollama), 사용자별 일일 한도 |
| GPU 사양 | 기본은 로컬 Ollama(20b, 메모리 16GB 이상 PC·맥). GPU 서버(VRAM 24GB급, vLLM)는 선택 | 리포트 처리량, 인프라 비용 |
| 사용자 인증 | 지도·insight는 비로그인 허용, 리포트·즐겨찾기·메모는 로그인(JWT) 필요 | API 권한, 요청 제한 설계 |
| 원본 장면 보관 기간 | 계절 합성 완료 후 90일(제외된 장면은 수집 후 30일, 5-4) | 디스크 용량, 재합성 가능 여부 |

## 2. 위성 데이터 접근·전처리

CDSE의 Sentinel-2 L2A 원본은 COG가 아니라 SAFE 패키지 안의 JPEG 2000 파일이다. 따라서 원본을 직접 읽지 않고, 수집 잡이 필요한 밴드만 받아 대상 지역 COG로 변환해 두는 방식을 쓴다([STAC 항목 예시](https://browser.stac.dataspace.copernicus.eu/collections/sentinel-2-l2a/items/S2B_MSIL2A_20260809T085559_N0512_R007_T35SMB_20260809T111845)).

### 2-1. 검색과 다운로드

| 단계 | 규칙 |
| --- | --- |
| 검색 | STAC `https://stac.dataspace.copernicus.eu/v1/`, 컬렉션 `sentinel-2-l2a`, 지역 bbox + 기간 + `eo:cloud_cover <= SATELLITE_MAX_CLOUD_PCT(기본 70). 장면 구름양은 타일 전체(약 110km) 기준이라, 실제 판단은 SCL 마스킹과 지역 내 유효 화소 20% 규칙에 맡긴다` ([STAC 문서](https://documentation.dataspace.copernicus.eu/APIs/STAC.html)) |
| 중복 제거 | 같은 타일·촬영일에 여러 processing baseline이 있으면 최신 baseline 하나만 사용. 나중 실행에서 같은 장면이 새 baseline으로 재처리되어 올라오면(장면 ID가 다름) 기존 행과 비교해 최신 하나만 쓰고 예전 행은 superseded로 둔다. 합성은 (타일, 촬영일)당 하나만 쓴다 |
| 다운로드 | CDSE S3(`eodata`) 접근 키로 필요한 파일만 받음: B02·B03·B04·B08(10m, B02·B03은 Before/After 트루컬러용), B11·SCL(20m), `MTD_MSIL2A.xml` |
| 변환 | 대상 지역으로 자른 뒤 원본 좌표계(UTM 52N, EPSG:32652) 그대로 10m COG 저장. B11은 bilinear, SCL은 nearest로 10m 리샘플링 |
| 정리 | 변환이 끝난 JP2 원본은 즉시 삭제, 변환 COG는 1장의 보관 기간을 따름 |

CDSE는 계정별 다운로드 한도가 있으므로, 백필 전에 [Quotas & Limitations](https://documentation.dataspace.copernicus.eu/Quotas.html)을 확인해 동시 다운로드 수를 정한다. 대안으로 CDSE의 Sentinel Hub API는 NDVI 같은 계산 결과를 바로 돌려주지만, 처리 단위 사용량이 차감되고 파이프라인 통제가 줄어 MVP에서는 쓰지 않는다.

검색은 pystac-client로 한다. pystac-client는 조건에 맞는 장면의 메타데이터만 돌려주고, 실제 파일(JP2)을 받으려면 CDSE 계정에서 발급한 S3 키가 따로 필요하다. 대전을 덮는 타일은 검색 결과의 장면 ID에 들어 있는 타일 코드(예: `T52S...`)로 확인하고, 대전이 두 타일에 걸치면 같은 날짜 장면을 합쳐 쓴다.

```python
from pystac_client import Client

cat = Client.open("https://stac.dataspace.copernicus.eu/v1/")
search = cat.search(
    collections=["sentinel-2-l2a"],
    bbox=[127.24, 36.18, 127.56, 36.50],   # 대전 대략 범위(경계 폴리곤으로 교체)
    datetime="2026-06-01/2026-08-31",
    filter={"op": "<=", "args": [{"property": "eo:cloud_cover"}, 70]},
    filter_lang="cql2-json",   # CDSE는 cql2-text를 받지 않는다(실측)
)
items = list(search.items())
tiles = {item.id.split("_")[5] for item in items}   # 예: {"T52SCF", ...}
```

STAC 항목의 에셋 키와 S3 접근 설정은 CDSE 문서([STAC 카탈로그 활용 가이드](https://dataspace.copernicus.eu/news/2025-4-15-exploring-cdse-stac-catalogue-powerful-metadata-discovery-and-abstraction-tool))와 STAC 브라우저의 실제 항목으로 확인했다.

| 필요한 밴드 | 에셋 키 |
| --- | --- |
| B02 · B03 · B04 · B08 (10m) | `B02_10m`, `B03_10m`, `B04_10m`, `B08_10m` |
| B11 (20m) | `B11_20m` |
| SCL (20m) | `SCL_20m` |
| (참고) 트루컬러 미리보기 | `TCI_10m` |

- 같은 밴드가 해상도별로 여러 키(`B04_10m`, `B04_20m`, `B04_60m`)로 들어 있으므로, 패턴 매칭이 아니라 위 키를 정확히 지정한다.
- 에셋 href는 `s3://eodata/.../{장면}.SAFE/GRANULE/.../IMG_DATA/R10m/{타일}_{날짜}_B04_10m.jp2` 형식이다. `MTD_MSIL2A.xml`은 href를 `.SAFE/`까지 자른 뒤 파일명을 붙여 경로를 만든다(메타데이터 에셋 키에 의존하지 않음).
- 같은 에셋에 https 다운로드 주소도 있지만 토큰이 필요하므로, 우리는 `s3://` 경로의 파일을 S3 키로 내려받는다(boto3).

```python
# boto3로 CDSE S3(eodata)에서 필요한 파일만 내려받는다(키는 .env)
client = boto3.client(
    "s3",
    endpoint_url=settings.CDSE_S3_ENDPOINT,   # https://eodata.dataspace.copernicus.eu
    region_name="default",
    aws_access_key_id=settings.CDSE_S3_ACCESS_KEY,
    aws_secret_access_key=settings.CDSE_S3_SECRET_KEY,
)
client.download_file("eodata", key, str(local_path))   # key = href에서 s3://eodata/ 뒤쪽
```

### 2-2. 반사율 변환

아카이브에는 여러 processing baseline이 섞여 있다([L2A baseline 현황](https://documentation.dataspace.copernicus.eu/Data/Others/Sentinel2_L2A_baseline.html)). baseline 04.00 이후 제품은 화소값에 오프셋이 더해져 있으므로, 오프셋을 하드코딩하지 않고 장면마다 메타데이터에서 읽는다.

```latex
\rho = \frac{DN + \mathrm{BOA\_ADD\_OFFSET}_{band}}{\mathrm{BOA\_QUANTIFICATION\_VALUE}}
```

- `BOA_ADD_OFFSET`(밴드별)과 `BOA_QUANTIFICATION_VALUE`는 `MTD_MSIL2A.xml`에서 읽고, 값이 없는 구형 제품은 오프셋 0으로 처리한다.
- DN 0은 nodata로 두고, 변환 후 음수 반사율은 0으로 자른다.
- `satellite_scene`에 `processing_baseline`, 밴드별 오프셋을 함께 저장해 나중에 검증할 수 있게 한다.
- 같은 날 두 타일에 걸친 장면은 행이 두 개지만 COG 하나를 함께 쓴다. 합성 입력은 `cog_path` 기준으로 중복을 없애, 그 날짜가 관측 2회로 세어져 최소 관측 수 판정과 중앙값이 틀어지지 않게 한다.
- Sentinel-2A·B·C 장면은 구분 없이 같은 것으로 취급한다.

### 2-3. 구름 마스킹(SCL)

| SCL 값 | 의미 | 처리 |
| --- | --- | --- |
| 0, 1 | nodata, 포화·결함 | 제외 |
| 3 | 구름 그림자 | 제외 |
| 8, 9 | 구름(중간·높은 확률) | 제외 |
| 10 | 얇은 권운 | 제외 |
| 11 | 눈·얼음 | 제외(겨울 NDVI 왜곡 방지) |
| 2, 4, 5, 6, 7 | 어두운 화소, 식생, 비식생, 물, 미분류 | 사용 |

장면의 지역 내 유효 화소 비율이 20% 미만이면 합성에서 뺀다. 전체 장면의 `eo:cloud_cover`가 낮아도 대상 지역만 구름에 덮일 수 있기 때문이다.

## 3. 좌표계·결과 카탈로그·계절·임계값 정의

위성 분석 결과는 계절 단위 COG로 만들어 결과 카탈로그에 날짜·범위와 함께 등록하고, 건물 지표는 조회 시 반경으로 잘라 계산한다. 건물별 결과는 미리 만들지 않는다.

### 3-0. 좌표계 규칙

벡터는 모두 EPSG:4326 geometry로 저장하고, 버퍼·거리·면적처럼 미터 단위가 필요한 계산은 `::geography`로 형변환해 처리한다. 4326 좌표 그대로 `ST_Buffer(geom, 500)`을 하면 단위가 ‘도(°)’가 되므로 금지한다.

| 용도 | 좌표계·타입 | 방식 |
| --- | --- | --- |
| DB 저장(건물, 카탈로그 bbox, 변화 폴리곤, 실거래 위치, 범죄주의 밀도 구역) | EPSG:4326 geometry | 유일한 원본. GIST 인덱스 + 거리 검색용 `CREATE INDEX ... USING GIST ((geom::geography))` |
| 버퍼·거리·면적 | geography | `ST_Buffer(geom::geography, 500)::geometry`, `ST_DWithin(a::geography, b::geography, 500)`, `ST_Area(geom::geography)` |
| 위성 결과 래스터(COG) | EPSG:32652 | DB 밖 파일, 원본 좌표계 유지 |
| 조회 시 반경으로 COG 읽기 | EPSG:32652 | 반경 폴리곤만 COG 좌표계로 변환해 마스크(래스터는 재투영하지 않음) |
| API 입출력 | EPSG:4326 | GeoJSON 표준 |
| 화면 표출 | EPSG:3857 | OpenLayers가 4326 GeoJSON을 변환, TiTiler·외부 WMS 타일은 3857로 요청 |

### 3-1. 결과 카탈로그(`raster_product`)

배치가 만드는 모든 결과 래스터는 이 테이블에 한 행씩 등록하고, 조회는 종류·기간·범위로 검색한다.

| 컬럼 | 내용 |
| --- | --- |
| `product_type` | `ndvi` · `ndbi` · `green_mask` · `truecolor` · `change_mask` |
| `year`, `season`, `period_start`, `period_end` | 합성 기간(계절) |
| `compare_period` | 예전 변화 결과(v1)의 비교 기준 기간(1·2·3년 전 같은 계절). 지금 쓰는 변화 결과(change\_v2)와 나머지 종류는 null |
| `bbox` | 결과 범위(Polygon, 4326), GIST 인덱스 |
| `crs`, `resolution_m` | EPSG:32652, 10 |
| `cog_path` | COG 아카이브 안의 경로 |
| `algo_version` | 알고리즘·임계값 버전(예: `green_v1`). 바뀌면 새 행으로 등록하고 이전 행은 남긴다. 변화 결과는 따로 change\_v2를 쓴다 |
| `scene_ids`, `valid_ratio` | 합성에 쓴 장면, 범위 안 유효 픽셀 비율 |
| `is_published` | 검증 통과 후 true. 조회는 true인 행만 검색 |

이 밖에 `region_code`(시도 코드. 재계산 키와 COG 경로에 들어간다, 11-2)와 `composited_at`(합성이 실제로 끝난 시각. 장면 COG 보관 기한의 기준, 5-4)이 있다.

```sql
SELECT id, year, season, cog_path
FROM raster_product
WHERE product_type = 'green_mask'
  AND is_published
  AND algo_version = :current_version
  AND ST_Intersects(bbox, :buffer_4326)
ORDER BY period_start DESC
LIMIT 13;
```

MVP는 대전 전역을 결과 하나로 저장하므로 기간당 보통 한 행이 검색된다. 지역을 늘리거나 타일 단위로 나눠 저장하면 한 반경에 여러 행이 걸릴 수 있으므로, 조회 로직은 처음부터 여러 COG의 픽셀 수를 합산하도록 만든다.

### 3-2. 조회 시 반경 통계

1. 반경: `ST_Buffer(geom::geography, r)::geometry`(r = 500 또는 1000).
2. 반경을 COG 좌표계(EPSG:32652)로 변환하고 `rasterio.mask.mask(crop=True, all_touched=False)`로 반경 창만 읽는다(픽셀 중심이 반경 안에 있는 픽셀만 포함).
3. 녹지율 = 녹지 픽셀 수 ÷ 유효 픽셀 수(nodata 제외). 유효 비율(유효 픽셀 ÷ 반경 내 전체 픽셀)이 50% 미만이면 `insufficient_data`.
4. 시계열은 13개 계절의 `green_mask`에 같은 계산을 반복한다. 시·구 기준선은 `region_stat`에서 읽는다.
5. 변화는 `change_area`를 반경과 `ST_Intersects`로 검색하고, 반경 안 면적은 `ST_Area(ST_Intersection(geom, 반경)::geography)`, 거리는 `ST_Distance(::geography)`로 구한다.
6. 변화는 그 지역의 가장 최근 여름 결과(change\_v2) 하나만 쓴다. 바뀐 기간별로 나누고, 같은 기간에서 1m 이내로 맞닿은 구역은 한 구역으로 합친다. 구역 모양은 다듬지 않는다(위성사진의 10m 칸과 맞아야 사진과 비교할 수 있다).
7. 결과는 (건물, 반경, 사용한 `raster_product` id 목록)을 키로 Redis에 캐시한다.

### 3-3. 계절과 합성

| 항목 | 규칙 |
| --- | --- |
| 계절 구간 | 봄 3–5월, 여름 6–8월, 가을 9–11월, 겨울 = Y년 12월\~Y+1년 2월(연도 Y로 기록) |
| 합성 시점 | 계절 종료 15일 후(늦게 등록되는 장면 반영) |
| 합성 방식 | 장면별로 NDVI·NDBI를 먼저 계산한 뒤 화소별 중앙값 |
| 최소 관측 수 | 화소당 유효 관측 3회 미만이면 nodata |
| 재합성 | 합성 후 같은 계절 장면이 추가되면 수동 재실행으로만 갱신 |

### 3-4. 임계값(초기값, P2에서 조정)

| 항목 | 초기값 | 조정 방법 |
| --- | --- | --- |
| 녹지 화소 | NDVI ≥ 0.4 | 시범 지역 공원·도로 샘플 화소로 확인 |
| 변화 구역 | 3-5의 change\_v2 기준 | 눈에 띄는 오탐이 보이면 그때 조정한다 |

### 3-5. 변화 찾기(`change_v2`)

여름 위성사진끼리만 비교한다. 다른 계절은 잎이 나는 시기가 해마다 달라 나무를 개발로 잘못 잡는다. 가장 최근 여름을 1·2·3년 전 여름과 비교하고, 비전 AI 없이 밴드 값으로 계산한다.

- 밝기 = (B04 + B03 + B02) ÷ 3, 흙빛 = (B04 − B02) ÷ (B04 + B02). 둘 다 게시된 트루컬러 COG의 반사율로 구한다.

| 종류 | 화소 조건 | 구역 조건 |
| --- | --- | --- |
| 헐린 땅(`cleared`) | 밝기 증가 > 0.06, 지금 밝기 > 0.16, 지금 NDVI < 0.3 | 지금 흙빛의 중앙값 > 0.06 |
| 채워진 땅(`filled`) | 밝기 감소 > 0.05, 과거 밝기 > 0.16, 과거 NDVI < 0.25 | 과거에 맨땅이던 해 흙빛의 중앙값 > 0.06 |
| 공통 | 8방향으로 붙은 화소를 한 구역으로 묶음 | 3,000㎡ 이상, 3×3 열림 뒤 남는 화소 35% 이상(가늘고 긴 조각 제외) |

- **바뀐 기간**: 화소마다 조건에 걸린 가장 가까운 해를 고르고, 구역에서 가장 많은 값을 그 구역의 기간으로 쓴다. 2026년 결과에서 `1y`는 2025–2026, `2y`는 2024–2025, `3y`는 2023–2024에 바뀐 곳이다.
- **한 땅은 한 번만**: 같은 자리는 마지막으로 바뀐 때 하나만 남는다. 헐렸다가 다시 지은 곳은 채워진 때만 나온다. 두 종류가 겹치면 조건을 다 통과한 헐린 땅을 우선한다.
- **종류는 저장만 한다**: 헐린 땅과 채워진 땅은 `change_area.kind`에 두고 화면과 API에는 내보내지 않는다.
- **예전 결과(v1)**: 지우지 않고 남겨 두며 조회하지 않는다. 다시 계산할 때는 `recompute_change_v2`(기본은 미리보기, `--apply`로 실행)를 쓴다.
- **한계**: 3,000㎡보다 작은 변화와 건물 내부 변화는 찾지 못하고, 무엇이 들어서는지는 알 수 없다. 강가처럼 물과 모래가 바뀌는 곳은 아직 걸러 내지 않는다.

## 4. 초기 적재(백필) 계획

서비스를 열려면 최신 계절과 그 이전 3년치, 총 13개 계절의 합성이 먼저 있어야 한다. 2026년 10월 기준이면 2023년 여름부터 2026년 여름까지다. 백필은 별도 로직이 아니라, `backfill` 명령(또는 `areas sync`)이 정기 잡과 같은 함수를 계절별로 차례로 호출한다.

1. **기반 적재**: 건물, 행정경계를 적재한다.
2. **장면 목록 작성(dry run)**: 13개 계절 전체를 STAC로 검색해 `satellite_scene`에 `status=listed`로 기록한다. 이 단계에서 총 장면 수·예상 다운로드 용량을 집계해 CDSE 한도 안에서 일정을 잡는다.
3. **계절 단위 처리**: 오래된 계절부터 다운로드 → COG 변환 → 합성(NDVI·NDBI·녹지 마스크·트루컬러) → 카탈로그 등록 순으로 한 계절을 끝내고 JP2 원본을 지운 뒤 다음 계절로 넘어간다. 디스크 최대 사용량이 한 계절분으로 제한된다.
4. **변화 분석**: 13개 계절 합성이 끝난 뒤 가장 최근 여름을 1·2·3년 전 여름과 비교해(3-5) 변화 마스크·`change_area`를 만들고 카탈로그에 등록한다.
5. **지역 기준선**: 계절별 구·시 평균 녹지율을 `region_stat`에 저장한다.
6. **공공데이터 백필**: 실거래 24개월(API), 건물·건축물대장(GIS건물통합정보 파일), 범죄주의 밀도 구역을 적재한다. 3–5단계와 병렬로 돌려도 된다.
7. **검증 후 게시**: 값 범위·지역 격자와의 일치·지역 경계 안 유효 비율(10% 이상)을 확인하고 카탈로그 행을 `is_published = true`로 바꾼다.

| 완료 기준 | 확인 방법 |
| --- | --- |
| 13개 계절 결과 존재 | `raster_product`에 계절별 ndvi·ndbi·green\_mask·truecolor 행이 모두 게시됨 |
| 계절별 유효 비율 | `valid_ratio`를 계절별로 기록(여름은 낮을 수 있음) |
| 변화 결과 | 가장 최근 여름의 `change_mask` 1행(change\_v2) + `change_area` |
| 조회 동작 | 샘플 건물 20곳에서 `insight`가 2초 안에 모든 항목을 반환 |

백필 중에는 정기 스케줄을 멈추고, 각 계절은 독립적으로 재시작할 수 있게 한다(5장 멱등성 규칙).

## 5. 배치 운영 규칙

모든 잡은 같은 입력으로 다시 돌려도 같은 결과를 내고(멱등), 실패하면 사용자는 직전 성공 결과를 계속 본다.

### 5-1. 스케줄(KST)

| 잡 | 실행 | 큐 | 비고 |
| --- | --- | --- | --- |
| `satellite_collect` | 5일마다 02:00 | io | 직전 실행 이후 등록된 장면만 다운로드·변환 |
| `season_composite` | 3/15, 6/15, 9/15, 12/15 03:00 | cpu | 계절 종료 15일 후, 아래 체인의 시작점 |
| `change_analysis`, `region_stat` | 합성 직후 병렬 | cpu | 체인. 변화 분석은 여름에만 돌고, 다른 계절은 건너뜀으로 기록(3-5) |
| `catalog_publish` | 두 잡 완료 후 | cpu | 검증 통과 시 카탈로그 게시(5-3) |
| change\_baseline | 게시 후 | cpu | 지역 공동주택(필지마다 한 번)의 반경 안 변화 면적 분포를 저장. 지금 insight는 이 값을 읽지 않는다 |
| `trade_sync` | 매일 04:00 | io | 당월·전월 재수집 |
| `register_sync` | 매월 1일 05:00 | io | MVP 제외(건축물대장 속성은 building\_load로 함께 적재, 8-6) |
| `safety_sync` | 매년 1월 5일 03:00 + 수동 | io | 범죄주의 밀도 구역 수집(범례는 고정 파일, layers/fixtures/crime\_legend\_tot.json) |
| `building_load` | 수동(새 파일을 받았을 때) | cpu | GIS건물통합정보 파일 적재 |

정리 잡은 매주 월요일 03:30에 cpu 큐에서 돈다(`seed_cleanup_schedule`): 보관 기한이 지난 장면 COG 정리(`cleanup_scene_cogs`)와 1년 지난 `index_run` 정리, 만료된 리프레시 토큰 기록 정리(SimpleJWT `flushexpiredtokens`)다. 정기 잡은 자동으로 등록되지 않고, seed 명령(11-4)을 실행해야 Beat에 등록된다. 장면 COG 정리는 실데이터 삭제 사고가 있었으므로, 실제 DB에서 dry-run 결과가 0건인 것을 확인한 뒤에만 등록한다. 정기 잡은 모두 디스패처가 활성 지역마다 따로 실행한다(11-4).

리포트는 스케줄 잡이 아니다. 사용자가 리포트를 요청하면 API가 gpu 큐에 생성 작업을 넣는다.

큐는 io(다운로드·외부 API), cpu(래스터·공간 연산), gpu(사용자가 요청한 리포트) 세 개로 나눠 무거운 연산이 수집을 막지 않게 한다.

### 5-2. 실행 규칙

| 항목 | 규칙 |
| --- | --- |
| 체이닝 | Celery canvas: `season_composite → group(change_analysis, region_stat) → catalog_publish` → change\_baseline. 앞 단계가 실패하면 뒤 단계는 실행하지 않음 |
| 멱등성 키 | `(job, region_code, year, season)`. `index_run`에는 year·season을 region\_code 문자열에 함께 넣어 기록한다(예: `30:2026:summer`). 같은 키의 기존 행을 한 트랜잭션 안에서 지우고 다시 쓴다 |
| 파일 쓰기 | 임시 경로에 쓴 뒤 완료 시 rename. 중간에 죽어도 반쯤 쓴 COG가 남지 않음 |
| 동시 실행 방지 | Redis 잠금 `lock:{job}:{region_code}`(TTL은 잡마다 고정: 수집 6시간, 합성 4시간, 변화 분석 2시간, 그 외 1시간). 잠금이 있으면 `skipped`로 기록 |
| 재시도 | 외부 호출 오류(네트워크, 5xx, 429)만 3회, 1·5·25분 간격. 데이터 오류는 재시도하지 않고 즉시 `failed` |
| 실행 기록 | `index_run.status`: queued → running → succeeded / failed / skipped, `error`에 예외 요약 |
| 알림 | `failed` 발생 또는 잡이 예상 시간의 2배를 넘기면 관리자 알림(채널은 9장). 알림은 아직 미구현이라 지금은 Django 관리자 화면의 index\_run과 areas status로 확인한다 |

### 5-3. 결과 게시

새 계절 결과는 검증(값 범위, 지역 격자와의 일치, 지역 경계 안 유효 비율 10% 이상)을 통과한 뒤에만 `raster_product.is_published`를 true로 바꾼다. 조회는 게시된 행만 검색하므로, 배치 도중에도 사용자는 일부만 만들어진 결과를 보지 않는다.

### 5-4. 보관

| 대상 | 보관 기간 |
| --- | --- |
| JP2 원본 | 변환 직후 삭제 |
| 장면별 COG | 합성에 쓰인 장면은 그 장면을 쓴 합성 중 가장 최근의 합성 완료 시각(raster\_product.composited\_at) 기준 90일(계절 끝 날짜 period\_end는 기준으로 쓰지 않는다. 몰아서 백필하면 받자마자 지워진다), 제외(excluded)된 장면은 수집 시각(satellite\_scene.collected\_at) 기준 30일, 대체(superseded)된 장면은 다음 정리 때. 수동 정리는 기본이 미리보기(dry-run)이고 승인 후 실행한다. 파일만 지우고 행은 남긴다. 파일이 지워진 계절을 다시 합성하면 조용히 진행하지 않고 멈추거나 그 장면을 다시 받는다 |
| 결과 COG, 변화 폴리곤, 카탈로그 | 영구(시계열 원천) |
| `index_run` | 1년 |

## 6. 조회 API 응답 스키마

프론트와의 계약은 두 갈래다. `GET /api/buildings/{id}/insight`는 조회 시 반경을 계산해 바로 돌려주고, 리포트·즐겨찾기·메모는 6-4의 사용자별 API로 다룬다. 화면 설계 전이므로 필드는 지표 단위로만 고정한다.

### 6-1. 공통 규약

| 항목 | 규칙 |
| --- | --- |
| 좌표 | 입출력은 WGS84(EPSG:4326), 폴리곤은 GeoJSON |
| 날짜 | ISO 8601, KST(`+09:00`) |
| 단위 | 면적 ㎡, 거리 m, 비율 %, 금액 만원(실거래 API 원본 단위) |
| 빈 값 | 항목이 없으면 `null`로 두고, 이유를 `missing[]`에 `{field, reason}`으로 기록 |
| 반경 | `radius`는 500 또는 1000만 허용 |

### 6-2. `insight` 응답 예시

값은 형식을 보여주기 위한 예시이다.

```json
{
  "status": "ready",
  "building": {"id": 18273, "pnu": "0000000000000000000", "name": "예시아파트", "dong_name": "101동", "address": "○○시 ○○구 ○○동 123", "use_type": "공동주택", "geometry": {"type": "Polygon", "coordinates": []}},
  "radius_m": 500,
  "radius_geometry": {"type": "Polygon", "coordinates": []},
  "as_of": {"satellite_period": "2026-06-01/2026-08-31", "trade_synced_at": "2026-10-16T04:12:00+09:00", "building_source_date": "2026-10-06", "register_synced_at": null, "crime_data_period": "2025-01/2025-12"},
  "green": {
    "ratio_pct": 23.4, "region_avg_pct": 18.1, "diff_pp": 5.3, "coverage_pct": 92,
    "series": [{"year": 2023, "season": "summer", "ratio_pct": 22.0, "coverage_pct": 71}]
  },
  "change": {
    "activity_level": "normal", "compare_year": 2026, "total_area_m2": 41200, "area_count": 5, "nearest_distance_m": 120, "nearest_area_m2": 900,
    "areas": [{"id": 551, "area_m2": 18300, "distance_m": 320, "period": "1y", "geometry": {"type": "Polygon", "coordinates": []}}],
    "periods": [{"period": "1y", "from_year": 2025, "to_year": 2026, "total_area_m2": 18300, "area_ratio_pct": 2.3, "area_count": 1, "areas": [{"id": 551, "area_m2": 18300, "distance_m": 320, "geometry": {"type": "MultiPolygon", "coordinates": []}}]}],
    "tiles": {"after": "http://localhost:8001/cog/tiles/WebMercatorQuad/{z}/{x}/{y}.png?url=/data/cog/30_2026_summer_truecolor.tif&bidx=1&bidx=2&bidx=3&rescale=0,3000", "before": {"1y": "http://localhost:8001/cog/tiles/WebMercatorQuad/{z}/{x}/{y}.png?url=..."}, "default_compare": "1y"}
  },
  "spec": {"use": "공동주택", "land_area_m2": 15230.5, "total_floor_area_m2": 48211.2, "bcr_pct": 18.2, "far_pct": 249.8, "approval_date": "2009-11-20", "age_years": 16},
  "trades": {"months": 24, "from_ym": "2024-10", "to_ym": "2026-09", "count": 87, "monthly": [{"ym": "2026-09", "deal_type": "sale", "median_price_per_m2": 812.3, "count": 5}]},
  "crime": {"max_grad": 7, "near_grad": 5, "flagged_area_m2": 640, "high_share_pct": 4.2},
  "my": {"is_favorite": true, "color": "#e8590c", "label": "후보 1순위", "folder_id": 4, "memo": "주말 현장 방문 예정", "report_count": 2},
  "missing": []
}
```

| `status` | 의미 | HTTP |
| --- | --- | --- |
| `ready` | 모든 섹션 있음 | 200 |
| `partial` | 일부 섹션 `null`, 사유는 `missing[]` | 200 |
| `pending` | 해당 범위의 위성 결과가 카탈로그에 없음, 위성 섹션만 `null` | 200 |

로그인한 경우 `my`에 내 표시(즐겨찾기·색상·라벨·메모)와 이 건물의 내 리포트 수가 들어가고, 비로그인이면 `my`는 `null`이다. 리포트 본문은 insight에 넣지 않는다.

`register_synced_at`은 건축물대장 동기화가 MVP 범위 밖이라 항상 `null`이다. `trades`는 매매만 집계하고(반경은 `radius`와 무관하게 500m 고정), 전월세는 저장만 한다. 기간은 직전 달까지 24개월(Asia/Seoul 기준)이고, 이번 달은 신고가 덜 들어와 뺀다. from\_ym·to\_ym에 그 기간을 담아 프론트가 날짜를 따로 계산하지 않게 한다.

`spec`의 `land_area_m2`·`total_floor_area_m2`·`bcr_pct`·`far_pct`는 저장된 값이 0이면 `null`로 내려준다. 원본 파일이 적히지 않은 값을 0으로 채워 두기 때문이다. DB 값은 그대로 두고 응답에서만 바꾸며, `missing[]`에는 넣지 않는다. 화면은 그 칸에 ‘데이터 없음’과 ‘건축물대장 미기재’를 보여준다. 한 단 전체의 데이터가 없을 때도 단 제목은 남기고 그 아래에 사유를 적는다.

trade\_synced\_at은 index\_run 중 job이 trade\_sync(일배치) 또는 trade\_backfill(수동 백필)이고 성공한 실행 가운데 가장 늦게 끝난 시각이다. 백필도 늘 이번 달부터 거꾸로 채우므로 두 job의 끝난 시각은 같은 뜻이고, insight 캐시 키도 이 값을 쓴다. change.areas는 면적이 큰 상위 3개 구역(지도 표시용)이고, nearest\_distance\_m·nearest\_area\_m2는 반경 안 전체 구역 중 건물에서 가장 가까운 구역의 거리·면적이다(구역이 없으면 null). area\_count는 반경 안 개발 징후 구역 전체 개수다. as\_of.building\_source\_date는 건물 데이터(GIS건물통합정보) 원본 파일의 기준일(Building.source\_date)이고, 화면의 건물 정보 단은 이 값을 '건물 데이터 YYYY.MM 기준'으로 보여 준다(건축물대장 동기화 시각인 register\_synced\_at과는 다른 값). building.dong\_name은 동 이름이고 없으면 null이다. 리포트 입력에서는 뺀다.

`change.periods`는 최신부터 늘 세 기간(`1y`·`2y`·`3y`)이고, 변화가 없는 기간도 0으로 넣는다(위 예시는 하나만 적었다). `to_year`는 `from_year + 1`이다. `area_ratio_pct`는 그 기간에 바뀐 면적 ÷ 반경 넓이 × 100(소수 첫째 자리)이고, `areas`에는 그 기간의 구역을 면적이 큰 순서로 모두 넣는다. 맞닿은 구역은 합친 뒤의 값이다(3-2).

`change.activity_level`은 최근 기간(`1y`)의 비율로만 정한다. 1% 미만 `little`, 1% 이상 5% 미만 `normal`, 5% 이상 `active`이고, 반올림하기 전 값으로 비교하며 500m와 1km에 같은 기준을 쓴다. 대전 공동주택 4,928필지의 500m 반경에서 86%·8%·6%로 나뉜다. `compare_year`는 비교에 쓴 가장 최근 여름의 연도다.

위쪽의 `total_area_m2`·`area_count`·`areas`·`nearest_*`는 세 기간을 합친 값이고 리포트가 쓴다. `periods`·`activity_level`·`compare_year`는 아직 리포트 입력에서 뺀다. 위성 결과가 전혀 없으면 `missing[]`에 `no_satellite_data`를, 위성사진은 있지만 변화 결과가 없으면 `no_change_v2_data`를 적고 `change`를 `null`로 둔다(변화 0으로 보여주지 않는다).

`radius_geometry`는 계산에 쓴 반경 도형(건물 외곽선 기준 버퍼, EPSG:4326, 좌표 소수 6자리)이다. 프론트는 반경을 직접 그리지 않고 이 도형을 쓴다. 위성 결과가 없어도 항상 들어 있고, 리포트 입력에서는 뺀다(7-2).

### 6-3. 에러 규약

에러 본문은 `{"error": {"code": "...", "message": "..."}}` 형식으로 통일한다. 입력값 검증 오류처럼 필드를 특정할 수 있으면 fields에 필드별 메시지 목록을 함께 담는다(예: {"email": \["이미 가입된 이메일입니다."\]}). fields가 없으면 message만 보여준다.

| HTTP | `code` | 상황 |
| --- | --- | --- |
| 400 | `INVALID_PARAM` | 반경·좌표·기간 파라미터 오류 |
| 404 | `BUILDING_NOT_FOUND` | 건물 ID 없음 |
| 404 | `NO_BUILDING_AT_POINT` | 클릭 좌표에 건물 없음 |
| 404 | `OUT_OF_COVERAGE` | 인덱싱 대상 지역 밖(미구현: 지금은 건물이 없으면 NO\_BUILDING\_AT\_POINT, 위성 결과가 없으면 status pending으로 응답한다) |
| 429 | `RATE_LIMITED` | 요청 제한 초과(9장) |
| 500 | `INTERNAL` | 서버 오류(요청 ID 반환은 미구현) |
| 401 | UNAUTHORIZED | 로그인이 필요한 API를 비로그인으로 호출, 토큰 만료 |
| 403 | FORBIDDEN | 다른 사용자의 리포트·표시에 접근 |
| 429 | REPORT\_QUOTA\_EXCEEDED | 사용자별 하루 리포트 생성 한도 초과 또는 이미 생성 중인 리포트 있음 |

이 밖에 대상이 없으면 404 `NOT_FOUND`(예: 없는 리포트), `/api/health`에서 DB나 Redis에 연결하지 못하면 503 `SERVICE_UNAVAILABLE`을 돌려준다.

### 6-4. 리포트·사용자 데이터 API

리포트는 건물 조회와 분리된 사용자별 리소스다. 생성 요청은 즉시 `report_id`를 돌려주고, 생성이 끝날 때까지 `status`는 `generating`이다. 프론트는 `GET /api/reports/{id}`를 status가 ready나 failed가 될 때까지 폴링한다(2초로 시작해 10초까지 간격을 늘린다). 로컬 Ollama(CPU)는 생성에 수 분이 걸릴 수 있어 60초 같은 고정 제한은 두지 않는다.

```json
POST /api/buildings/18273/reports
{"radius_m": 500, "report_type": "custom", "prompt": "아이 둘 키우는 4인 가족 실거주 관점에서 녹지와 주변 공사 위주로 봐줘"}
→ 202 {"report_id": 9912, "status": "generating"}

GET /api/reports/9912
→ 200 {
  "report_id": 9912, "building_id": 18273, "radius_m": 500,
  "report_type": "custom", "user_prompt": "아이 둘 키우는 ...", "template_version": null, "prompt_version": "v1",
  "status": "ready", "model": "gpt-oss:20b", "created_at": "2026-10-16T14:02:11+09:00",
  "data_as_of": {"satellite_period": "2026-06-01/2026-08-31", "trade_synced_at": "2026-10-16T04:12:00+09:00", "crime_data_period": "2025-01/2025-12", "trades_from_ym": "2024-10", "trades_to_ym": "2026-09", "building_source_date": "2026-10-06"},
  "result": {"title": "...", "answer": "...", "evidence": [{"index": 0, "keys": ["green.ratio_pct"]}], "limitations": ["통학 거리는 제공 데이터에 없음"]}
}
```

목록(`GET /api/buildings/{id}/reports`)은 리포트마다 `id`, `report_type`, `user_prompt`, `status`, `created_at`을 준다. 상세 응답에도 `user_prompt`가 들어 있고(template이면 `null`), 실패한 리포트는 `result` 대신 `error`에 실패 사유가 들어간다.

완료된 리포트의 data\_as\_of는 생성 당시 입력에서 읽는다: 위성 기간(satellite\_period), 실거래 동기화 시각(trade\_synced\_at), 범죄 데이터 기간(crime\_data\_period), 실거래 집계 기간(trades\_from\_ym·trades\_to\_ym), 건물 데이터 기준일(building\_source\_date). 예전 리포트에 없는 값은 null이다. 화면의 각주는 근거 키를 출처별로 묶어 '라벨들 — 출처, 기간'으로 보여 주고, 묶음 사이는 ‘ · '로 잇는다(출처: green 위성영상 녹지 분석, change 위성영상 변화 탐지, trades 국토교통부 실거래가, crime 생활안전지도, spec GIS건물통합정보. 조회 조건 키는 빼고, 기간이 없으면 출처만).

| 항목 | 규칙 |
| --- | --- |
| 소유 | 리포트·표시는 만든 사용자만 조회·삭제(모든 API에 소유자 검사) |
| 개수 | 건물·사용자당 리포트 수 제한 없음, 목록은 최신순 |
| 생성 한도 | 사용자별 하루 20건(초기값), 동시 생성 1건. 초과 시 429 `REPORT_QUOTA_EXCEEDED` |
| 재생성 | 기존 리포트는 고치지 않고 새 리포트로 만든다(생성 당시 입력 보존) |
| 프롬프트 | 500자 이내, `template`이면 비워둔다 |

```json
PUT /api/buildings/18273/mark
{"is_favorite": true, "color": "#e8590c", "label": "후보 1순위", "memo": "주말 현장 방문 예정, 주차 확인"}
```

| 필드 | 규칙 |
| --- | --- |
| `is_favorite` | 즐겨찾기 여부 |
| `color` | 정해둔 팔레트 8색 중 하나 또는 `null`(자유 색상은 받지 않음) |
| `label` | 20자 이내, 지도에 띄우는 텍스트 |
| `memo` | 2,000자 이내, 지도에는 표시하지 않고 건물 상세에서만 보임 |
| `folder_id` | 넣을 즐겨찾기 폴더. null이면 ‘미분류’(6-5) |

`is_favorite`가 false이고 `color`·`label`·`memo`가 모두 비면 행을 삭제한다(`folder_id`는 즐겨찾기일 때만 의미가 있다). `GET /api/me/buildings?bbox=`는 현재 지도 범위 안의 내 표시 건물을 GeoJSON으로 돌려준다(10-4). 즐겨찾기가 아니어도 색상·라벨·메모를 남긴 건물은 포함하고, 이름·동 이름·주소를 표시한 순서대로 주며, 메모는 본문 대신 has\_memo로만 알린다. folder\_id를 주면(미분류 null 포함) 즐겨찾기만 돌려준다. 즐겨찾기가 아닌 건물의 color는 직접 지정한 색만 나온다(폴더 색·기본 색을 물려받지 않는다).

### 6-5. 즐겨찾기 폴더(트리)

즐겨찾기는 폴더 트리로 묶는다. 폴더 안에 폴더를 둘 수 있고, 건물은 한 폴더에만 속하며 폴더가 없으면 ‘미분류’다.

| 항목 | 규칙 |
| --- | --- |
| 구조 | `favorite_folder(id, user_id, parent_id, name, color, is_hidden, sort_order)`, `parent_id`는 자기 참조, 최대 깊이 5 |
| 건물 소속 | `user_building.folder_id`, 건물당 폴더 하나 |
| 이동 | 폴더를 자기 하위 폴더 아래로 옮기는 요청은 400 `INVALID_PARAM`(순환 방지) |
| 정렬 | 같은 부모 안에서 `sort_order` 순 |
| 삭제 | 하위 폴더와 건물을 상위 폴더로 옮긴 뒤 삭제(즐겨찾기는 해제하지 않음) |
| 조회 | 사용자의 폴더 전체를 한 번에 읽어 서버에서 트리로 조립(폴더 수가 적어 재귀 쿼리 불필요) |
| 지도 필터 | `/api/me/buildings?folder_id=`는 하위 폴더의 건물까지 포함 |

```json
GET /api/me/favorites
→ 200 [
  {"id": 1, "name": "대전 후보", "color": "#e8590c", "is_hidden": false, "building_count": 3,
   "children": [
     {"id": 4, "name": "유성구", "color": null, "is_hidden": false, "building_count": 2, "children": []}
   ]},
  {"id": null, "name": "미분류", "building_count": 5, "children": []}
]
```

`building_count`는 그 폴더에 직접 속한 건물 수다.

### 6-6. 건물 검색 API

`GET /api/buildings/search?q=`는 건물을 단지 단위로 묶어 돌려준다. 한 필지에 여러 동이 있으면 이름과 주소가 똑같아 구분할 수 없기 때문이다.

| 항목 | 규칙 |
| --- | --- |
| 찾기 | 검색어를 띄어쓰기로 나누고, 모든 낱말이 들어 있는 건물을 찾는다. 비교 대상은 공백을 없앤 ‘건물명 + 동명’과 ‘법정동명 + 지번’이다. 대소문자는 구분하지 않고, `%`와 `_`는 글자 그대로 찾는다 |
| 묶기 | 같은 PNU이고 공백을 없앤 건물명이 같으면 한 결과다. 이름이 없는 건물은 이름 없는 것끼리 묶는다. 검색어에 맞은 건물만 넣으므로 ‘크로바 101동’은 건물 하나짜리 결과가 된다 |
| 정보 없는 건물 | 건물명·동명·용도가 모두 없는 건물은 같은 PNU에 정보가 있는 건물이 있으면 뺀다. 정보 없는 건물뿐이면 도형 면적이 가장 큰 하나만 넣는다. 지도에서는 그대로 고를 수 있다 |
| 결과 순서 | 건물명 전체나 지번이 정확히 같은 것, 건물명이 검색어로 시작하는 것, 나머지 순. 같은 순위면 연면적 합이 큰 것, 그다음 id 순 |
| 묶음 안 순서 | 동 이름을 사람이 읽는 순서로(1동, 2동, 10동, 상가). 동 이름이 없으면 뒤에 연면적이 큰 순 |
| 개수 | 결과는 최대 20개이고 묶음 기준이다. 묶음 안의 건물은 자르지 않는다 |
| 대표 건물 | `id`, `name`, `address`, `center`는 묶음에서 연면적이 가장 큰 건물의 값 |

```json
{"results": [
  {"id": 1, "pnu": "0000000000000000000", "name": "예시아파트", "address": "○○시 ○○구 ○○동 123",
   "center": {"lon": 127.38, "lat": 36.35}, "building_count": 22,
   "buildings": [{"id": 1, "dong_name": "101동", "use_name": "공동주택", "floors_above": 12, "total_floor_area_m2": 5424.42}]}
]}
```

`floors_above`와 `total_floor_area_m2`는 0이면 `null`로 준다(6-2의 `spec`과 같은 이유).

묶기와 순위는 SQL에서 끝내고 상위 20개 묶음의 건물만 자세히 읽는다. 건물명이나 지번 검색은 수십 ms 안에 끝난다. ‘대전’처럼 거의 모든 건물이 걸리는 한 낱말은 약 0.5초가 걸린다(2026-12-27 측정). 공개할 때 부담이 되면 같은 검색어의 결과를 짧게 캐시한다(미구현).

## 7. gpt-oss 리포트 명세

리포트는 반경 계산 결과 JSON(맞춤 리포트는 사용자 프롬프트 추가)만 입력으로 받고, JSON 스키마로 고정된 출력을 내며, 기계 검증을 통과한 것만 저장한다. 사용자가 요청할 때 만들기 때문에 수치 응답과 분리해 비동기로 처리한다.

### 7-1. 서빙 설정

| 항목 | 값 |
| --- | --- |
| 서버 | OpenAI 호환 `/v1/chat/completions`. 기본은 로컬 Ollama(`gpt-oss:20b`, `http://host.docker.internal:11434/v1`)이고, NVIDIA GPU가 있으면 vLLM(`openai/gpt-oss-20b`)을 쓸 수 있다. 주소·모델은 `.env`의 `LLM_BASE_URL`, `LLM_MODEL`로 바꾼다. Ollama는 `:cloud`가 붙지 않은 로컬 모델만 쓴다 |
| 추론 수준 | low. 시스템 프롬프트 문구가 아니라 요청 파라미터(reasoning\_effort)로 넘기고 .env의 LLM\_REASONING\_EFFORT로 바꾼다. medium은 실측에서 성공률이 같고 3\~8배 느려서 low를 유지한다 |
| 컨텍스트 | Ollama는 OLLAMA\_CONTEXT\_LENGTH를 16384 이상으로 둔다. 기본값 4096에서는 입력(최대 약 3,900토큰)과 출력이 한도에 걸려 응답이 잘리는 것을 토큰 사용량 로그로 확인했다(합계가 매번 4096). Ollama는 넘치면 에러 없이 앞부분을 잘라낸다 |
| 샘플링 | temperature 0.3, max\_tokens 4,000(아래 출력 강제 참고) |
| 출력 강제 | `response_format`은 `json_object`(Ollama·vLLM 공통 지원)로 JSON만 받고, 7-3(기본 템플릿)·7-6(맞춤) 스키마 준수는 검증기(7-4)에서 확인한다. `max_tokens`는 4000: gpt-oss가 추론 토큰을 먼저 쓰기 때문에 1200이면 JSON이 비어서 끊기는 문제를 실측으로 확인했다 |
| 동시성 | API가 gpu 큐에 넣고 워커가 LLM 서버(Ollama 또는 vLLM)에 보냄. 제한 시간은 `LLM_TIMEOUT_SECONDS`(기본 480초. CPU 실측이 약 12.6토큰/초라 4,000토큰이면 5분쯤 걸린다) |

### 7-2. 프롬프트 구성

```text
[system]  (v3)
역할: 한국 부동산 입지 분석 리포트 작성자
규칙:
- 숫자를 직접 쓰지 않는다. 숫자가 필요한 자리에는 {{키 경로}}만 쓴다.
  예: 녹지율은 {{green.ratio_pct}}입니다.
- 평균 대비처럼 방향이 있는 비교는 *_direction 값을 따르고, 차이는 *_abs 자리 표시로 쓴다.
- 입력에서 null이거나 없는 항목은 숫자 없이 '정보 없음'으로 쓴다.
- 입력에 없는 주제(학교, 교통, 상권 등)는 추측하지 않고
  '제공된 데이터에는 이 정보가 없습니다'라고 쓴다.
- 매수·매도 권유, 수익 예측, 단정 표현을 쓰지 않는다.
  금지어: 매수 추천, 매도 추천, 반드시, 확실히 오른다, 위험, 안전
  (대신 '주의가 필요하다', '유의할 점'을 쓴다)
- 개발 변화는 '개발 징후'로만 표현한다.
- 범죄 등급은 '최근 1년 범죄 발생 밀도'로만 표현한다.
문체: 한국어 평서문, 용어 사전(녹지율, 용적률 등) 표기 준수
출력: 필드별 설명만 둔다(실제처럼 보이는 출력 예시 없음)

[user]
입력: { insight 응답에서 geometry·radius_geometry·tiles·my를 뺀 JSON
        + 방향 필드(*_abs, *_direction) }
```

프롬프트는 코드가 아닌 파일(`prompts/report_template_v<N>.txt`, `prompts/report_custom_v<N>.txt`)로 관리하고, 버전을 `report.template_version` 또는 `report.prompt_version`에 저장해 어느 프롬프트로 만든 리포트인지 추적한다. 지난 버전 파일은 기록용으로 남긴다.

| 버전 | 바뀐 점 | 이유 |
| --- | --- | --- |
| v1 | few-shot 출력 예시 2건, 숫자를 모델이 직접 씀 | 최초 설계 |
| v2 | 출력 예시를 없앴고 필드별 설명만 둠, 금지어와 대체 표현을 규칙에 명시 | 모델이 입력 대신 예시의 숫자·문장을 베낌(서로 다른 리포트의 실패 사유가 글자까지 같았음). 입력이 큰 건물에서 성공 0/3 → 3/3 |
| v3 | 숫자는 {{키}} 자리 표시로만, 방향 필드, ‘데이터에 없음’ 규칙, 금지어 ‘안전’ | 숫자를 다른 항목에 갖다 쓰거나(녹지 차이를 범죄 밀도로) 방향을 뒤집고, 없는 학교 정보를 지어내는데 검증기가 통과시킴 |
| v4 | 해요체로 통일. 생활·시세 관점(질문형은 답변)에 항목 하나 단위의 해석을 허용: 사실과 해석을 한 문장에, 비교 대상·기준을 근거로, '\~한 편이에요'처럼 단정하지 않게. 종합 판정·추천·미래 예측·행동 권유는 금지. 실거래 추세와 개발 징후 비중을 계산 필드로 더함. 반복 문장·단위 중복은 재시도 대신 렌더 단계에서 자동 교정 | v3는 값만 옮겨 적어 뜻은 읽는 사람이 판단해야 했고, '실거주에 적합' 같은 종합 판정이 금지어에 없어 통과했음. 대전 건물 10곳 비교에서 재시도 3회 안 성공 v3 8/10, v4 10/10 |
| v5 (2026-12, 템플릿·질문형 기본) | 해석은 백엔드가 조건을 계산해 만든 해석 조각({{interp.이름}})으로만 한다. 모델은 이 건물에서 켜진 조각의 이름과 방향 없는 설명·치환 후 글자 수만 필드별로 보고, 조각을 골라 순서대로 이어 붙인다. 직접 쓰는 문장은 사실만(비교·판단·오르내림 어휘 금지), 요약에는 조각을 쓰지 않는다. 유의할 점은 켜진 risk\_\* 조각으로 서버가 채운다. 모델 입력 JSON에는 interp 섹션을 넣지 않는다. 기계적인 실수는 재시도 대신 자동 교정 | v4는 모델이 해석 문장을 직접 써서 비약·방향 모순·주제 섞기를 검증기로 사후에 막아야 했고, 막을 때마다 새 실수가 나왔다. 대전 13곳 2회씩: 템플릿 v5 25/26, v4 24/26. 질문형 5곳×질문 3개: v5 14/15 |

### 7-3. 출력 스키마

| 필드 | 타입 | 제약 |
| --- | --- | --- |
| `summary_3lines` | string\[\] | 정확히 3개, 각 80자 이내 |
| `living_view` | string | 400자 이내 |
| `investment_view` | string | 400자 이내 |
| `risks` | string\[\] | 0–3개, 각 120자 이내 |
| `evidence` | object\[\] | `{section, index, keys[]}`, section은 summary·living·investment·risks 중 하나. v3부터는 모델이 쓰지 않고 백엔드가 문단별 자리 표시 키에서 만든다 |

v3에서는 모델이 `{{키 경로}}` 자리 표시가 들어간 문장을 내고, 백엔드가 검증 뒤 실제 값을 단위와 함께 채워 저장한다. 화면과 상세 API가 받는 필드 모양은 위 표와 같고, 자리 표시 원문은 payload에만 남긴다(필드 이름은 구현 때 정한다).

| 키 종류 | 표시 예 | 단위 근거 |
| --- | --- | --- |
| `*_pct` | 23.4% | 비율 |
| `*_pp`, `*_pp_abs` | 12.7%p | 비율 차이 |
| `*_m2` | 41,200㎡(소수 .0은 지움) | 면적 |
| `*_per_m2` | 262.4만원/㎡ | 실거래 금액은 만원 단위(원 단위로 쓰면 1만 배 틀림) |
| `*_grad` | 7등급 | 범죄 발생 밀도 등급 |
| `count` | 3건 | 건수 |
| `months`, `*_months` | 24개월 | 기간 |
| `*_years` | 16년 | 연수 |
| `*_m` | 138.8m | 거리·반경 |
| 문자열 값 | 그대로 | 날짜·용도 등 |

리포트 입력에만 더하는 계산 필드(insight API 응답은 그대로):

| 필드 | 내용 | 자리 표시로 쓰기 |
| --- | --- | --- |
| `green.diff_pp_abs` | 녹지율과 지역 평균의 차이(절댓값) | 가능 |
| `green.diff_direction` | 높음·낮음·같음 | 금지. 모델이 자연스러운 말로 쓰고 검증기가 확인 |
| `crime.max_grad_level`, `crime.near_grad_level` | 고등급·고등급 아님(기준 HIGH\_GRAD\_THRESHOLD=8, 그 밖의 구간은 근거가 없어 두지 않음). 등급이 null이면 넣지 않음 | 금지. 방향과 같은 방식 |
| `trades.latest_ym`, `trades.latest_median_price_per_m2`, `trades.latest_count` | 중앙값이 있는 가장 최근 달 | 가능 |
| `trades.radius_m` | 실거래 반경(500m 고정) | 가능 |
| trades.recent\_window\_avg\_price\_per\_m2, trades.prior\_window\_avg\_price\_per\_m2 | (v4) 최근 12개월·그 전 12개월 각각, 거래가 있는 달의 중앙값을 그 달 거래 건수로 가중 평균. 한 구간이라도 거래 있는 달이 3개월 미만이면 추세 필드를 하나도 넣지 않음 | 가능 |
| trades.trend\_diff\_per\_m2, trades.trend\_diff\_pct | (v4) 두 구간 차이와 변화율(절댓값). 쓰는 문장에 두 구간 값도 함께 있어야 함 | 가능 |
| trades.trend\_direction | (v4) 상승·하락·보합. 변화율 절댓값이 1% 미만이면 보합 | 금지. 자연스러운 말로 쓰고 검증기가 확인(보합이면 오르내림 말 금지) |
| change.area\_share\_pct | (v4) 반경 안으로 잘린 개발 징후 면적 ÷ 반경 폴리곤(ST\_Buffer)의 실제 면적 × 100. 0\~100 | 가능 |
| green.yoy\_diff\_pp, green.yoy\_diff\_pp\_abs, green.yoy\_diff\_direction | (v5) 최신 계절과 같은 계절·1년 전 항목의 녹지율 차이(증가·감소). 그 항목이 series에 없으면 넣지 않음 | 금지. 조각 안에서만 |
| trades.volume\_prior\_count, trades.volume\_recent\_count, trades.volume\_trend\_diff\_count, trades.volume\_trend\_diff\_pct, trades.volume\_trend\_direction | (v5) 가격 추세와 같은 12개월 반반 구간의 거래 건수 합과 차이. 게이트도 같음. \|변화율\| 15% 미만이면 보합 | 두 건수는 가능, 차이·방향은 금지 |
| change.nearest\_distance\_m, change.nearest\_area\_m2 | (v5 입력·insight 공통) 반경 안 전체 구역 중 가장 가까운 구역. v3·v4 입력에서는 뺀다 | 가능 |
| interp.<이름> | (v5 입력에만) 조건이 맞을 때만 생기는 해석 조각 {text, keys, desc}. 생활 관점: green\_vs\_region(평균과 방향이 다를 때), green\_yoy(\|1년 차이\| 5%p 이상), green\_change\_timing(녹지 감소 + 최근 1년 개발 징후), crime\_grade\_compare(두 등급 있을 때), crime\_high\_share(고등급 비중 10% 이상). 시세 관점: trades\_price\_trend, trades\_volume\_trend(추세 필드 있을 때), change\_share(비중 0 초과), change\_nearest(100m 이내). 유의할 점: risk\_high\_crime\_grade(건물 50m 이내 고등급), risk\_change\_present(개발 징후 비중 10% 이상). 녹지 비교는 '산림을 포함한 시·구 전체 평균'으로 기준을 밝힌다. evidence에는 조각 이름 대신 keys가 들어간다 | {{interp.이름}} 하나가 문장 전체 |

목록 칸 번호를 쓰는 자리 표시(`trades.monthly.0` 등)는 금지한다. `monthly`는 오래된 달부터 정렬돼 있어 모델이 0번을 최근 달로 오해하기 쉽다. 필요한 값은 위처럼 미리 계산한 필드로 준다.

프롬프트에는 코드 한 곳(`reports/placeholders.py`)에서 만든 **키 용어집**(키마다 한 줄 뜻, 예: `crime.near_grad` = 건물 50m 이내 최고 등급)과 **등급 체계**(1\~10등급, 숫자가 클수록 밀도가 높고 8등급 이상이 고등급)를 넣는다. 모델이 키 이름만 보고 뜻을 짐작해 ‘인근 지역’, ‘중간 정도’ 같은 틀린 해석을 하던 것을 막기 위해서다.

렌더러는 값을 채울 때 두 가지를 고친다. 자리 표시 바로 뒤에 같은 단위 기호가 또 있으면(공백 하나까지) 하나를 빼고(㎡㎡, %%, 건건 방지), 바로 뒤의 조사(은/는, 이/가, 을/를, 와/과, 으로/로, 이며/며, 이다/다)를 바뀐 값의 마지막 소리에 맞춘다. 받침은 읽는 소리 기준이다(%는 퍼센트, ㎡는 제곱미터, m는 미터로 받침 없음. 등급·건·년·개월은 받침 있음, ㄹ 받침은 ‘로’).

### 7-4. 검증과 재시도

1. JSON 파싱과 스키마 검사를 통과해야 한다. 응답의 `finish_reason`이 `length`면 파싱 전에 ‘토큰 한도로 응답이 잘림’으로 실패 처리한다. (v3) 모델이 낸 `evidence`는 실패가 아니라 버리고 백엔드가 다시 만든다.
2. (v3) 자리 표시의 키가 입력에 있고 값이 `null`이 아니어야 한다. 목록 칸 번호 경로와 `*_direction`·`*_grad_level` 자리 표시는 실패다. (v1·v2) `evidence`의 모든 키가 같은 조건을 만족해야 한다.
3. (v3) 자리 표시 밖 본문에는 숫자를 쓸 수 없다. 예외는 서비스 고정 상수(0, 1, 반경 50m, 거래 기간 24개월)뿐이다. 자리 표시 바로 뒤에 말 단위(미터, 퍼센트, 제곱미터, 평방미터)가 오면 실패다. (v1·v2) 본문의 모든 숫자가 입력값(반올림 허용)과 일치해야 하고, 천 단위 콤마가 들어간 숫자는 하나로 읽는다.
4. (v3) 비교: `{{green.diff_pp_abs}}`가 들어간 문장에는 `{{green.ratio_pct}}`와 `{{green.region_avg_pct}}`도 있어야 하고, `diff_direction`과 맞는 말(‘높’/‘낮’)이 있고 반대 말은 없어야 한다. ‘같음’이면 둘 다 없어야 한다.
5. (v3) 등급 평가: 범죄 키(`crime.*`) 자리 표시가 하나라도 있는 필드 전체에서, 고등급 level이 없는데 높다는 평가(‘밀도가 높’, ‘높은 등급’ 등)가 있거나 고등급인데 낮다는 평가가 있으면 실패다. 평가어 목록은 코드 한 곳에 둔다. 문장 단위로 보면 등급을 적은 문장과 평가하는 문장이 나뉘 때 빠져나가서 필드 단위로 본다.
6. 글자 수 제한은 자리 표시를 실제 값으로 바꾼 뒤의 길이로 검사한다.
7. 금지어 목록(매수 추천, 매도 추천, 반드시, 확실히 오른다, 위험, 안전 + v4에서 v3·v4 공통으로 더한 판정어 '실거주에 적합'·'살기 좋'·'추천'·'유망'·'투자 가치가 높'·'저평가'·'고평가'·'최적'·'이상적'과 예측어 '오를 것'·'내릴 것'·'떨어질 것'·'상승할 것'·'하락할 것'·'오를 '·'내릴 '·'전망'·'예상'·'예측')에 걸리지 않아야 한다. 이미 관측된 추세('올랐어요', '오르는 흐름이에요')는 걸리지 않는다. 재시도 피드백에는 필드 이름과 대신 쓸 표현을 적는다.
8. (v3·v4) 등급 표현: 문장이 쓴 등급 키(반경 안 최고 등급 / 건물 50m 이내 최고 등급)의 level과 '고등급이에요'·'고등급이 아니에요' 같은 표현이 어긋나면 실패다.
9. (v3·v4) 실거래 추세 비교: 추세 차이 자리 표시가 들어간 문장에는 두 구간 값이 함께 있어야 하고 trend\_direction과 맞는 말이 있어야 한다. 보합이면 높·낮·오르·내리·상승·하락 같은 말이 없어야 한다.
10. (v4) 해석 필드(생활·시세 관점, 질문형 답변)의 문장은 자리 표시를 하나 이상 가지거나, 상용구('정보 없음', '제공된 데이터에는 이 정보가 없어요/없습니다')여야 한다. 한 문장에 서로 다른 주제(녹지·범죄·실거래·개발 징후)의 자리 표시를 함께 쓰면 인과처럼 읽혀 실패다.
11. (v4) 유의할 점에는 확인해 볼 만한 것만 쓴다: 고등급이 아닌 등급만 말하는 문장('문제없음')이 있으면 실패다. 요약·유의할 점·해석 필드의 문장은 해요체('요'로 끝남)여야 한다.
12. (v4, 재시도 대신 자동 교정) 필드 사이에 같은 문장이 반복되면 뒤쪽 필드에서 지운다(요약은 건드리지 않고, 필드가 비면 '정보 없음'). 자리 표시 값 뒤에 같은 단위가 띄어쓰기와 섞여 또 오면 떼어 낸다. 받침에 맞지 않는 조사·어미(예요/이에요, 오용된 '에요', 괄호 뒤 조사)는 고친다.
13. (v5) 4·9·10번과 11번의 '문제없음' 검사는 하지 않는다(해요체 검사는 남는다)(해석이 조각으로만 나와 생길 수 없는 실수). 대신 다음을 검사한다: 조각 밖 문장의 비교·판단 어휘(높·낮·많·넓·좁의 활용형, 적은·적어, '보다', 편이에요, 풍부·쾌적·부족·양호·우수·열악, 가깝·가까이·멀, 오르·올랐·내리·내렸·상승·하락·늘었·줄었·거의 같), 조각 안에서만 쓰는 키(diff\_pp·diff\_pp\_abs·trend\_diff\_\*·yoy\_\*·volume\_trend\_\* 등)의 직접 사용, 필드에 허용되지 않은 조각, 조각 토큰 앞뒤에 붙은 말(토큰 끝은 문장 경계로 본다), 템플릿에서 쓸 수 있는 조각이 있는데 하나도 안 쓴 필드, 최근 거래월 값(latest\_median\_price\_per\_m2·latest\_count)을 쓴 문장에 latest\_ym 누락, 한계 문장까지 해요체. 요약에서 비교 어휘가 걸리면 '두 값을 나란히 적되 견주지 마라'로 안내한다.
14. (v5, 재시도 대신 자동 교정) 검증 전: {{interp.X.text}}·접두사 빠진 {{X}} 토큰 고치기, 조각 토큰 앞에 붙은 문장 아닌 꼬리표 떼기, 한 칸에 든 요약 3문장 나누기, 유의할 점을 켜진 risk\_\* 조각으로 채우기, 템플릿 필드에 조각이 하나도 없으면 우선순위대로 글자 수 안에서 덧붙이기, 한계 문장의 내부 이름(spec·green·crime·trades·change)을 한국어로 바꾸기. 렌더 전: 같은 조각 중복, 다른 조각의 keys에 포함되는 조각(같으면 risk\_\*를 남김), 쓴 조각의 keys로 다 덮이는 사실 문장, 필드 사이 반복 문장을 지운다. 템플릿 리포트에서는 마지막으로, 생활·투자 관점의 사실 문장 중 자리 표시 키가 모두 요약에 이미 나온 키인 문장도 지운다(조각 문장은 남김, 질문형은 해당 없음). 조각 뒤에 겹친 마침표는 하나로 합친다. 고정 상수로 12개월(TREND\_HALF\_MONTHS)도 허용한다.

실패하면 실패 사유(중복 제거, 최대 10개, 글자 수 초과는 필드·줄 번호·글자 수 포함)를 덧붙여 최대 2회 재생성한다. 응답이 잘렸던 시도 다음에는 ‘추론을 짧게 하고 바로 JSON으로 답하라’를 더한다. 그래도 실패하면 `status: failed`로 저장하고 하루 생성 한도에서 차감하지 않는다.

| 실패 종류 | 사용자에게 보이는 문구 |
| --- | --- |
| 형식 검증 실패 | 형식에 맞는 리포트를 만들지 못했어요. 다시 시도해 주세요. |
| LLM 연결 실패 | 리포트 서버에 연결하지 못했어요. 잠시 후 다시 시도해 주세요. |
| LLM 타임아웃 | 응답이 너무 오래 걸려 중단됐어요. 잠시 후 다시 시도해 주세요. |
| 오래된 generating(시작 후 시도 수 × LLM 제한 시간 + 5분, 기본 29분) | 생성이 너무 오래 걸려 중단됐어요. |

원문 사유는 로그와 payload의 `error_detail`에만 남기고 상세 API에는 고정 문구만 내보낸다. 작업 시작·끝에서는 ‘아직 generating일 때만’ 저장해, 오래됨 정리와 생성 완료가 겹쳐도 서로 덮지 않는다. 시도마다 토큰 사용량과 `finish_reason`을 로그에 남긴다.

### 7-5. 품질 판정과 처리량

| 항목 | 기준 |
| --- | --- |
| 평가 샘플 | 주택 유형·녹지율·변화 유무가 고루 섞인 건물 50개 |
| 채점 | 사실 정확성, 한국어 자연스러움, 유용성 각 1–5점(사람 채점) |
| 통과 기준 | 사실 오류 0건, 자연스러움 평균 4점 이상 |
| 모델 선택 | 20b가 통과하면 20b, 아니면 같은 샘플로 120b 평가 |
| 처리량 산정 | 건당 생성 시간(토큰 수 ÷ 측정 처리량)과 동시 요청 수로 대기 시간을 추정해, 첫 생성 30초 목표(GPU 서빙 기준)를 지킬 수 있는 동시 생성 수를 정한다. 지금은 사용자당 동시 생성 1건으로 고정했다(6-4) |
| 측정 도구 | python manage.py preview\_report <건물 id> --type template\|custom --prompt-version v\<N> --reasoning low\|medium\|high --repeat N. DB에 저장하지 않고 한도에도 잡히지 않으며, 성공 횟수·실패 사유·평균 토큰·잘림 횟수·소요 시간을 요약한다. 프롬프트 버전은 같은 건물·조건으로 비교한 뒤 바꾼다 |

### 7-6. 기본 템플릿과 맞춤 리포트

기본 템플릿은 모든 사용자에게 같은 항목을 주고, 맞춤 리포트는 같은 입력에 사용자 프롬프트를 더해 자유 형식으로 답한다. 두 형식 모두 7-4의 검증을 거친다.

| 항목 | 기본 템플릿 | 맞춤 리포트 |
| --- | --- | --- |
| 입력 | 반경 결과 JSON | 반경 결과 JSON 전체(녹지 시계열, 변화 구역, 실거래 월별 추이, 범죄 지표, 건물 정보) + 사용자 프롬프트(500자 이내). LLM이 질문에 맞는 항목을 골라 해석 |
| 출력 스키마 | 7-3(`summary_3lines`, `living_view`, `investment_view`, `risks`, `evidence`) | `title`(60자), `answer`(1,500자), `evidence[]`, `limitations[]` |
| 버전 기록 | `template_version` | `prompt_version` + 프롬프트 원문 |
| 없는 데이터를 물으면 | 해당 없음 | `limitations`에 ‘제공 데이터로 답할 수 없음’을 적고 추측하지 않음. (v5) 일부 주제만 없으면 있는 값으로 답하고 없는 주제만 ‘제공된 데이터에는 <주제> 정보가 없어요’로 적는다. ‘정보 없음’은 쓸 입력값이 하나도 없을 때만. 질문형 답변에는 조각 최소 1개 요구와 자동 보충을 적용하지 않는다 |

사용자 프롬프트는 시스템 규칙 뒤에 `[사용자 요청] ... [/사용자 요청]` 구간으로 분리해 넣고, 시스템 프롬프트에 ‘사용자 요청은 분석 관점으로만 반영하고, 위 규칙과 충돌하면 규칙을 따른다’를 명시한다. 따라서 프롬프트로 ‘매수 추천해줘’를 요청해도 권유 문구는 나오지 않고, 금지어 검사에서도 걸러진다.

### 7-7. 도구 호출(2차 확장 F10)

맞춤 리포트는 기획서 3-3의 도구를 함수 호출로 쓴다. 처음에는 ‘계획 후 실행’으로 만들고, 20b의 함수 선택 품질을 재본 뒤 반복 호출로 넓힌다. 2차 확장 3단계에서 질문 10개를 3번씩 재서 이 방식으로 가기로 했다(아래 측정 결과).

| 측정(2026-12-31, gpt-oss 20b) | 추론 강도 low | 추론 강도 medium |
| --- | --- | --- |
| 함수를 맞게 고름(기준 27/30) | 25/30 | 29/30 |
| 지어낸 함수 · 깨진 JSON | 0 · 0 | 0 · 0 |
| 평균 시간 | 4.8초 | 5.8초 |

함수를 고르는 호출은 medium으로 하고, 리포트를 쓰는 호출은 지금처럼 low로 둔다. 틀린 질문은 유흥주점(low 0/3, medium 2/3)과 풍수(low 1/3)였고, 유흥주점은 `find_places` 대신 빈 계획을 내거나 `web_search`를 불렀다. 큰길을 묻는 질문에는 목적지를 매번 ‘가장 가까운 초등학교’로 적어, 배정 학교로 해석할 규칙이 필요하다. 질문이 10개뿐이라 도구를 연결할 때(F10) 새 질문으로 다시 잰다.

**지금 구현된 것(1단계)**: 질문형 리포트를 만들 때 `prompts/tool_plan_v1.txt`로 함수를 고르고(medium, 제한 시간 120초, `LLM_TOOL_PLAN_TIMEOUT_SECONDS`), 고른 함수를 실행해 `report.input_snapshot["tools"]`에 저장한다. 함수는 `reports/tools.py`에 있고 지금은 `assigned_elementary_school` 하나다. 고르기는 한 번만 하고, 실패해도 리포트는 그대로 만든다. 결과는 아직 리포트 글에 나오지 않는다.

1. 모델이 질문을 함수 계획(JSON)으로 바꾼다. 함수는 ‘지금 보는 건물’ 기준이라 좌표·SQL 인자가 없다.
2. 백엔드가 허용 목록에 있는 함수만, 정해진 횟수 안에서 실행한다.
3. 결과는 키를 붙여 리포트 입력에 더하고, 모델이 v3 규칙(자리 표시)로 리포트를 쓴다.
4. 웹 검색에서 가져온 문장은 출처 URL을 달고, 검증기는 그 URL이 이번 생성에서 실제로 조회한 결과인지, 웹에서 가져온 숫자가 그 본문에 있는지 확인한다.

| 함수 | 들어가는 값 | 돌아오는 것 |
| --- | --- | --- |
| `find_places` | 업종 또는 상호 키워드, 반경 | 개수, 가장 가까운 곳까지 거리, 이름 몇 개 |
| `assigned_elementary_school` | 없음 | 통학구역의 초등학교 이름과 직선거리(m). 공동 통학구역이면 모두 |
| `major_road_crossings` | 목적지 | 도보 경로가 건너는 큰길 수와 등급 |
| `route_time` | 내 기준 장소, 이동 수단 | 소요 시간(대중교통은 저장 불가라 리포트에 넣지 않음) |
| `web_search` | 검색어 | 제목, URL, 본문 일부 |

## 8. 공공데이터 연동 상세

실거래는 주택 유형마다 공개되는 위치 정보가 달라 매칭 규칙과 목표를 유형별로 나눈다. 특히 단독·다가구는 개인정보 보호를 위해 지번이 일부만 제공되므로 건물 단위 매칭이 불가능하다([공공데이터포털 단독/다가구 전월세 API](https://www.data.go.kr/data/15126472/openapi.do)).

### 8-1. 실거래 매칭

| 주택 유형 | 위치 정보 | 매칭 단위 | 매칭 규칙 | 목표 매칭률 |
| --- | --- | --- | --- | --- |
| 아파트 | 법정동 + 본번·부번, 단지명 | 단지(같은 PNU의 건물 전체) | 매매는 응답의 코드로 PNU를 바로 조립하고, 전월세는 aptSeq → PNU 대응을 먼저 쓴 뒤 없으면 법정동명 + 지번으로 조립한다(8-7). 단지명 유사도 매칭은 미구현 | 95% |
| 오피스텔 | 법정동 + 지번, 건물명 | 필지 | 지번 → PNU | 90% |
| 연립·다세대 | 법정동 + 지번, 건물명 | 필지 | 지번 → PNU | 90% |
| 단독·다가구 | 법정동 + 지번 일부 | 법정동 | 건물 매칭 안 함. 법정동 단위 시세로만 집계 | 해당 없음 |

- 아파트 거래에는 동 정보가 없으므로, 건물 화면의 ‘해당 건물 거래’는 단지 전체 거래로 표시한다.
- 반경 500m 시세 집계는 PNU가 매칭된 거래만 쓴다. 단독·다가구의 법정동 단위 값(`trades.district_detached`)은 아직 미구현이다. 그래서 단독주택 건물은 `trades`를 `null`로 주고 `missing`에 사유(`detached_house_district_not_implemented`)를 넣는다.
- 계약해제로 표시된 거래는 집계에서 제외한다.
- ㎡당 단가는 매매만 계산(거래금액 ÷ 전용면적)하고, 전월세는 보증금·월세를 환산 없이 따로 저장한다(전월세는 아직 insight 집계에 넣지 않는다).
- 매칭 실패 건은 `trade.pnu = null`로 저장하고 사유를 남겨 매칭률을 유형별로 모니터링한다.

### 8-2. 호출량과 한도

| 데이터 | 수집 방식 | 일상 호출(대전 5개 구) | 백필 호출(대전 5개 구) |
| --- | --- | --- | --- |
| 실거래(8종: 4개 유형 × 매매·전월세) | API, 시군구 × 계약월 | 5개 구 × 8종 × 2개월 = 80회 + 페이지 | 5개 구 × 8종 × 24개월 = 960회 + 페이지 |
| 건축물대장(표제부·총괄표제부) | GIS건물통합정보 속성 사용(세움터 파일은 2단계) | 없음 | 없음(파일 적재) |
| 건물 폴리곤(GIS건물통합정보) | 파일 다운로드 | 없음(새 파일을 받을 때 수동 적재) | 없음(파일 적재) |
| 범죄주의구간 GetFeatureInfo | API, 2km 구역(필요 시 4분할) | 없음(연 1회) | 수백 회 |

실거래 API 호출은 공공데이터포털 개발계정 한도(API별 일 10,000회) 안에 들어온다. 건축물대장 속성은 GIS건물통합정보 파일에 포함돼 있어 별도 호출이 필요 없다(8-6).

### 8-3. 범죄 안전(생활안전지도 범죄주의구간)

범죄 안전은 생활안전지도의 [범죄주의구간(전체)](https://www.safemap.go.kr/opna/data/dataViewRenew.do?objtId=205) 레이어를 쓴다. 경찰청이 5대 범죄(살인·강도·성폭력·절도·폭력)의 최근 1년 발생을 밀도분석해 밀도 구역마다 10단계 등급(`GRAD`)을 매긴 데이터라, 시군구가 아니라 건물 반경 단위로 집계할 수 있다([공공데이터포털 설명](https://www.data.go.kr/data/15101797/openapi.do)).

| 항목 | 내용 |
| --- | --- |
| 호출 | WMS `safemap.go.kr/openapi2/IF_0087_WMS`, 레이어 `A2SM_CRMNLHSPOT_TOT`, 스타일 `A2SM_CrmnlHspot_Tot_Tot`, `GetFeatureInfo`(GeoJSON 응답). 단, 공식 게이트웨이(openapi2, serviceKey 필요)는 GetMap만 허용하고 GetFeatureInfo는 막혀 있어(실측 400), 수집은 지도 화면이 쓰는 내부 GeoServer www.safemap.go.kr/geoserver_pos/safemap/wms(인증 불필요, SRS EPSG:900913=3857)로 한다. 비공식 경로라 공지 없이 바뀌거나 막힐 수 있으므로 호출을 적게·천천히 한다. 지도 레이어 표시는 공식 GetMap을 쓴다 |
| 응답 속성 | `OBJT_ID`, `TY_CD`(10201000 = 전체), `GRAD`, `CTPRVN_CD`, `SGG_CD`. `TY_CD는 10201000.0처럼 실수로 오므로 int(float(값))로 비교한다. TY_NM`은 인코딩이 깨져 오므로 쓰지 않고 `TY_CD`로 판별 |
| 데이터 기간·갱신 | 최근 1년 분. 실제 기간은 수집 시 원본 기준 기간을 확인해 .env의 CRIME\_DATA\_PERIOD에 적는다(현재 수집분 2025-01/2025-12). 원본이 갱신돼도 같은 데이터를 다시 받으며 기간만 바꾸지 않는다, 연 1회 갱신 → `safety_sync` 연 1회와 맞음 |
| 제공 형식 제약 | WMS만 제공(그리드 XML은 준비 중) → 전체 다운로드가 없어 배치에서 구역 단위 GetFeatureInfo로 수집(8-4) |

### 8-4. 범죄주의구간 수집

1. 먼저 probe\_crime\_feature\_cap 명령으로 서버의 실제 결과 상한을 재서 .env의 CRIME\_FEATURE\_CAP에 넣는다(값이 없으면 수집을 시작하지 않는다). 그다음 지역 bbox를 2km × 2km 구역으로 나눈다(수집할 때만 쓰는 임시 구역).
2. 구역마다 `GetFeatureInfo`를 한 번 호출한다. `BBOX`는 구역, 조회 지점은 구역 중앙, 픽셀 버퍼는 구역 전체를 덮는 크기, `FEATURE_COUNT`는 크게, 응답은 GeoJSON으로 받는다.
3. 반환된 피처 수가 `FEATURE_COUNT` 또는 CRIME\_FEATURE\_CAP 중 작은 값 이상이면 잘렸을 수 있으므로(서버에 숨은 상한이 있을 수 있다), 그 구역을 4등분해 다시 호출한다(최소 250m까지). 서버에 픽셀 버퍼 상한이 있으면 구역 크기를 그에 맞춰 줄인다.
4. 구역 경계에 걸친 구간은 여러 번 오므로 `OBJT_ID`로 중복 제거해 `crime_segment(objt_id, grad, data_period, geom MultiPolygon 4326)`에 저장한다.
5. 진행 상황을 구역 단위로 `crime_fetch_progress(cell_id, region_code, status, feature_count, fetched_at)`에 기록해, 중간에 끊기면 미완료 구역부터 이어서 돌린다.
6. 요청 사이에 1–2초 간격을 두고, 429·503·타임아웃은 1·5·25분 간격으로 최대 3회 재시도한다. 그래도 실패한 구역은 `failed`로 남겨 다음 실행에서 다시 시도한다.
7. 호출량은 구역 수와 분할 호출을 합쳐 수백 회 수준이다.

### 8-5. 건물 범죄 지표

`GRAD` 하나로 ‘주변 범죄 수준’을 판단하되, 반경 안에 등급이 다른 밀도 구역이 여럿 있으므로 대표값 규칙을 정해 둔다. 지표는 조회 시 반경과 겹치는 `crime_segment` 밀도 구역으로 계산하고, 면적은 `ST_Area(ST_Intersection(geom, 반경, 1e-7)::geography)`(세 번째 인자 gridSize는 GEOS 3.9의 포함 관계 교차 버그 회피용)로 구한다.

| 지표 | 정의 | 쓰임 |
| --- | --- | --- |
| `crime.max_grad` | 반경과 겹치는 구역의 `GRAD` 최댓값 | ‘주변에서 가장 높은 등급’ |
| `crime.near_grad` | 건물에서 50m 이내 구역의 최고 등급 | 건물 바로 앞 수준 |
| `crime.flagged_area_m2` | 반경 안 주의구역의 총 면적(㎡) | 주의구간이 얼마나 넓게 퍼져 있는지 |
| `crime.high_share_pct` | 반경 안 주의구역 면적 중 고등급(`GRAD` ≥ 8) 구역 면적의 비율 | 고등급 구간의 비중 |

주의구간이 없는 곳은 ‘안전’이 아니라 ‘주의구간 미지정’으로 표현하고, 리포트에는 데이터 기간(CRIME\_DATA\_PERIOD)을 함께 적는다. 확인 결과와 운영 규칙은 다음과 같다.

- **등급 방향(확인됨)**: 범례는 1등급 연노랑(#ffffb2)에서 10등급 진적색(#bd0026)으로, 높을수록 최근 1년 범죄 발생 밀도가 높았던 구간이다. 제공처는 ‘등급이 높은 지역이 현재 위험하다는 의미는 아니다’라고 고지하므로, 화면·리포트에서 ‘위험’ 표현을 쓰지 않고 이 고지를 함께 표시한다.
- **고등급 기준**: 범례의 적색 계열인 8–10등급을 고등급으로 둔다(7등급부터 아래는 주황·노랑 계열).
- **응답·좌표계(확인됨)**: GetFeatureInfo 응답에 밀도 구역 geometry가 포함되고, WMS는 EPSG:3857 요청을 지원한다.
- **이용 조건(확인됨)**: 지도 표시와 집계 모두 사용할 수 있다. 레이어에는 고지(`WARN`)와 출처를 함께 표시한다.
- **데이터 기간**: 수집할 때 확인한 실제 기간을 `data_period`에 기록해 화면·리포트에 표시한다.
- **범위**: 교통·화재 등 다른 안전 레이어는 MVP에서 제외하며, 추가할 때도 같은 수집 방식을 쓴다.

### 8-6. 건물 데이터(GIS건물통합정보) 적재

브이월드에서 받은 대전 파일(`AL_D010_30_20261009`)을 직접 열어 확인했다. 건물 175,270동(Polygon), 좌표계 EPSG:5186, 한글 인코딩 CP949, 데이터 기준일 2026-10-06이다. 건물 도형에 건축물대장 표제부 속성(용도·구조·면적·사용승인일·층수 등)이 이미 붙어 있어, 별도 건축물대장 파일 없이도 스펙 카드를 만들 수 있다.

| 확인 항목 | 결과 | 적재 규칙 |
| --- | --- | --- |
| PNU(A2) | 전 건물에 19자리로 있음, 필지 121,011개 | 실거래·필지 연결 키 |
| 한 필지의 건물 수 | 25,036개 필지에 2동 이상, 최대 215동(아파트 단지) | 실거래 ‘단지 전체’ 매칭(8-1)과 일치 |
| 식별자 | A0(원천도형ID)는 대부분 중복, A1(GIS건물통합식별번호)도 460행 중복 | 자체 일련번호를 PK로 두고 A1은 일반 인덱스. 재적재용 고정 키 building\_key는 A1(중복이면 A1\_순번)으로 만든다 |
| 대장 속성 | 69.5%만 있음. 나머지는 면적·층수가 0으로 채워져 있음 | A8(용도코드)이 비면 수치 0을 NULL로 바꿔 적재, 화면은 ‘대장 정보 없음’ |
| 잘못 적힌 수치 | 연면적 2개(예: 둔산동 1413, 36,207,549㎡), 건폐율 7개(예: 둔산동 1383, 19,533%) | 그 값만 NULL로 적재하고 짐작해서 고치지 않는다. 연면적은 층당 면적(연면적 ÷ 지상·지하 층수 합, 합이 0이면 1)이 100,000㎡를 넘으면서 건축면적의 10배를 넘거나 건축면적이 없을 때, 건폐율은 100%를 넘을 때다. 화면은 ‘데이터 없음’과 ‘건축물대장 미기재’ |
| 건물명·동명 | 6.9%·8.5%만 있음 | 이름 검색은 공동주택 위주, 주소 검색은 지번(A4 + A5) 기준 |
| 도형 | 유효하지 않은 도형 3개 | `ST_MakeValid` 후 EPSG:5186 → 4326 변환 |
| 범위 | 경도 127.248–127.554, 위도 36.193–36.498 | 위성 검색 bbox에 사용 |

| 원본 컬럼 | 의미 | `building` 컬럼 |
| --- | --- | --- |
| A1 | GIS건물통합식별번호 | `gis_bldg_id` |
| A2 | 고유번호(PNU) | `pnu` |
| A3 · A4 · A5 | 법정동코드 · 법정동명 · 지번 | `bjd_code`, `bjd_name`, `jibun` |
| A8 · A9 | 건축물용도코드 · 용도명 | `use_code`, `use_name` |
| A11 | 건축물구조명 | `structure` |
| A12 · A14 · A15 | 건축면적 · 연면적 · 대지면적(㎡) | `building_area_m2`, `total_floor_area_m2`, `land_area_m2` |
| A13 | 사용승인일자 | `approval_date` |
| A16 | 높이(m) | `height_m` |
| A17 · A18 | 건폐율 · 용적률(%) | `bcr_pct`, `far_pct` |
| A20 | 위반건축물여부 | `is_violation` |
| A24 · A25 | 건물명 · 동명 | `name`, `dong_name` |
| A26 · A27 | 지상 · 지하 층수 | `floors_above`, `floors_below` |
| A22 | 데이터기준일자 | `source_date` |

A0, A6·A7(특수지, PNU에 포함), A10, A19, A21, A23, A28은 적재하지 않는다. MVP에서는 세움터 건축물대장 파일을 받지 않고, 이 파일에 없는 세대수·총괄표제부(단지 전체 정보)가 필요해지면 2단계에서 추가한다. 새 파일을 받으면 `load_buildings` 명령으로 다시 적재한다. building\_key 기준으로 덮어써서(upsert) 건물 id가 유지되고(즐겨찾기·리포트 연결 보존), 새 파일에서 빠진 건물은 같은 시도 안에서만 is\_active=false로 둔다(파일을 사람이 내려받으므로 스케줄 잡으로 돌리지 않는다).

### 8-7. 실거래 유형별 필드 정규화

실거래 API는 유형·거래별로 따로 있고 응답 필드도 제각각이다. 8종을 자체 httpx 클라이언트로 각각 호출하고, 응답을 아래 표대로 `trade` 공통 스키마에 맞춘다. 표의 태그는 국토부 기술문서(8종 전부)에서 확인한 실제 응답 태그다. 요청 주소는 `https://apis.data.go.kr/1613000/{서비스명}/get{서비스명}`, 요청변수는 8종 모두 `serviceKey`, `LAWD_CD`(5자리), `DEAL_YMD`(6자리), `pageNo`, `numOfRows`로 같다. 태그 → 컬럼 대응은 `publicdata/trade_fields.py` 한 곳에 두고, 외부 라이브러리는 쓰지 않는다.

| trade 컬럼 | 아파트 매매(상세) | 아파트 전월세 | 오피스텔 매매 | 오피스텔 전월세 | 연립다세대 매매 | 연립다세대 전월세 | 단독다가구 매매 | 단독다가구 전월세 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 서비스명 | RTMSDataSvcAptTradeDev | RTMSDataSvcAptRent | RTMSDataSvcOffiTrade | RTMSDataSvcOffiRent | RTMSDataSvcRHTrade | RTMSDataSvcRHRent | RTMSDataSvcSHTrade | RTMSDataSvcSHRent |
| 시군구코드 | sggCd | sggCd | sggCd | sggCd | sggCd | sggCd | sggCd | sggCd |
| 법정동 | umdCd · umdNm | umdNm | umdNm | umdNm | umdNm | umdNm | umdNm | umdNm |
| 지번 | landCd · bonbun · bubun (+ jibun) | jibun | jibun | jibun | jibun | jibun | jibun(가려짐) | 없음 |
| 단지·건물명 | aptNm · aptSeq | aptNm · aptSeq | offiNm | offiNm | mhouseNm | mhouseNm | 없음 | 없음 |
| 주택유형 | 없음 | 없음 | 없음 | 없음 | houseType | houseType | houseType | houseType |
| 면적(area\_m2) | excluUseAr | excluUseAr | excluUseAr | excluUseAr | excluUseAr (+ landAr) | excluUseAr | totalFloorAr (+ plottageAr) | totalFloorAr |
| 금액 | dealAmount | deposit · monthlyRent | dealAmount | deposit · monthlyRent | dealAmount | deposit · monthlyRent | dealAmount | deposit · monthlyRent |
| 계약일 | dealYear · dealMonth · dealDay | 같음 | 같음 | 같음 | 같음 | 같음 | 같음 | 같음 |
| 해제 | cdealType · cdealDay | 없음 | cdealType · cdealDay | 없음 | cdealType · cdealDay | 없음 | cdealType · cdealDay | 없음 |
| 층·건축년도 | floor · buildYear | floor · buildYear | floor · buildYear | floor · buildYear | floor · buildYear | floor · buildYear | buildYear | buildYear |
| 전월세 부가 | 없음 | contractType · contractTerm · useRRRight · preDeposit · preMonthlyRent | 없음 | 왼쪽과 같음 | 없음 | 왼쪽과 같음 | 없음 | 왼쪽과 같음 |

정규화 규칙은 다음과 같다.

- **PNU 조립**: 시군구코드(5) + 법정동코드 뒷 5자리 + 산 여부(지번이 '산'으로 시작하면 2, 아니면 1) + 본번 4자리 + 부번 4자리. 아파트 매매(상세) 외에는 법정동이 이름으로만 오므로, `region`(level=bjd)에서 같은 시군구 안의 이름으로 코드를 찾는다. 따라서 실거래 수집 전에 `load_regions --level bjd`가 끝나 있어야 한다.
- **지번은 문자열로 읽는다**: '1952-5' 같은 지번이 날짜로 자동 변환되는 사례가 가이드 예시에도 보인다. 날짜로 바뀐 값은 매칭하지 않고 실패로 집계한다.
- **금액**: 만원 단위, 쉼표를 제거해 정수로 바꾼다.
- **해제**: 해제여부가 'O'이면 `is_canceled=true`, 해제사유발생일은 `YY.MM.DD` 형식을 날짜로 변환한다. 해제 거래는 저장하되 집계에서 제외한다.
- **단독·다가구**: 지번이 가려지거나 없으므로 `pnu=null`, 법정동 단위 집계에만 쓴다(8-1).
- **구분 컬럼**: `house_type`(아파트·오피스텔·연립다세대·단독다가구), `deal_type`(sale·rent)을 호출 종류에서 채운다.

기술문서를 대조하며 드러난 주의점은 다음과 같다.

- **태그 대소문자가 일정하지 않다**: 아파트 전월세의 도로명 태그(`roadnm` 등)가 소문자이고, 상업업무용은 `cdealtype`이다. XML 태그는 대소문자를 무시하고 읽는다.
- **문서마다 http와 https가 섞여 있다**: 모두 https로 호출한다.
- **아파트 전월세는 aptSeq로 PNU를 얻는다**: 아파트 매매(상세)와 전월세 모두 단지 일련번호(`aptSeq`)를 주므로, 매매에서 만든 `aptSeq → PNU` 대응을 전월세 매칭에 먼저 쓰고, 없을 때만 법정동명 + 지번으로 조립한다. 그래서 아파트는 매매를 먼저 수집한다.
- **단독·다가구 전월세에는 지번 태그가 아예 없다**: 면적은 `totalFloorAr`(연면적)로 온다.
- **연립다세대는 `houseType`으로 연립·다세대를 구분한다**: 필요하면 `trade`에 세부 유형으로 저장한다.
- **범위 밖 4종**: 토지·분양권전매·상업업무용·공장창고 기술문서도 확인했지만 MVP에서는 수집하지 않는다. 상업업무용은 상권 관련 맞춤 리포트에 쓸 수 있는 후보다.

#### 확인된 명세: 아파트 매매(상세)

국토부 기술문서(`아파트 매매 실거래가 상세자료 기술문서.hwp`)와 [공공데이터포털 상세 페이지](https://www.data.go.kr/tcs/dss/selectApiDataDetailView.do?publicDataPk=15126468)로 확인했다. 나머지 7종도 각 기술문서로 확인해 위 대응표에 반영했다.

| 항목 | 내용 |
| --- | --- |
| 요청 주소 | `https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev` |
| 요청변수 | `serviceKey`(필수), `LAWD_CD`(필수, 법정동코드 앞 5자리), `DEAL_YMD`(필수, 계약년월 6자리), `pageNo`, `numOfRows` |
| 응답 | XML만 제공. 성공은 `resultCode=000`, 페이지는 `body.totalCount`로 계산 |
| 한도 | 개발계정 일 10,000회(자동승인), 초당 최대 30건 |
| 재시도할 오류 | 01(내부 오류), 04(HTTP), 05(타임아웃), 23(초당 한도 초과) |
| 재시도하지 않을 오류 | 10(파라미터), 12(서비스 없음), 20·30·31(인증·권한), 22(일일 한도 초과) |

| 응답 태그 | 의미 | trade 컬럼·용도 |
| --- | --- | --- |
| `sggCd` | 법정동시군구코드 | `sgg_code`, PNU 1–5자리 |
| `umdCd` | 법정동읍면동코드(5자리) | PNU 6–10자리 |
| `landCd` | 법정동지번코드(예: 1) | PNU 11자리(일반·산 구분, 실제 값으로 확인) |
| `bonbun` · `bubun` | 본번·부번(각 4자리) | PNU 12–19자리 |
| `umdNm` | 법정동명 | 참고 |
| `jibun` | 지번(예: 202-3) | 참고 |
| `aptNm` · `aptSeq` | 단지명 · 단지 일련번호 | 단지명 매칭, 단지 식별 |
| `excluUseAr` | 전용면적 | `area_m2` |
| `dealYear` · `dealMonth` · `dealDay` | 계약 연·월·일 | `deal_ym`, 계약일 |
| `dealAmount` | 거래금액(만원, 쉼표 포함) | `price` |
| `floor` · `buildYear` | 층 · 건축년도 | 참고 |
| `cdealType` · `cdealDay` | 해제여부 · 해제사유발생일 | `is_canceled`, 해제일 |
| `aptDong` | 아파트 동명(등기 완료 건만) | 있으면 동 단위 매칭에 활용 가능 |

아파트 매매는 PNU를 응답만으로 바로 조립할 수 있다(`sggCd + umdCd + landCd + bonbun + bubun`). 기술문서의 명세 표는 `umdCd`와 `umdNm`의 샘플 값이 서로 바뀌어 적혀 있으므로, 같은 문서의 XML 응답 예제(`umdCd=17500`, `umdNm=숭인동`)를 기준으로 한다. 빈 값은 공백 한 칸(`<cdealType> </cdealType>`)으로 오므로 파싱할 때 strip 후 빈 문자열을 null로 바꾼다. 매매는 `aptDong`이 등기 완료 건에만 공개되므로, 아파트 거래는 여전히 단지 단위 매칭을 기본으로 한다.

### 8-8. 학교와 초등학교 통학구역 적재(2차 확장 F7)

건물의 배정 초등학교는 거리가 아니라 통학구역으로 찾는다. 대전에서 학교가 하나로 정해진 구역의 건물 중 25.5%는 가장 가까운 초등학교와 배정 학교가 다르다(2026-12-31 측정).

원본은 한국교육시설안전원의 파일 세 개이고 `data/raw/`에 직접 받아 둔다. 세 파일은 함께 바꾼다. 통학구역이 시도 경계를 넘기 때문에 지역으로 나누지 않고 전국을 한 번에 적재한다.

| 테이블 | 원본 | 내용 | 행 수(2026-12-31) |
| --- | --- | --- | --- |
| `school` | 전국초중등학교위치표준데이터(CSV) | 초·중·고 이름, 학교급, 설립 형태, 분교 여부, 운영 상태, 주소, 위치. PK는 `school_id` | 12,004 |
| `school_zone` | 초등학교통학구역(SHP, EPSG:5186, CP949) | 구역 이름, 공동 구역 여부(`is_shared`), 교육지원청, 도형. PK는 `zone_id` | 7,132 |
| `school_zone_school` | 학교학구도연계정보(CSV) | 구역과 학교의 연결. 한 구역에 학교가 여러 곳일 수 있다 | 11,608 |

적재 명령은 `python manage.py load_schools`이다. `--dry-run`은 쓰지 않고 건수만 보여주며 `index_run`에 `skipped`(사유 dry-run)로 남는다. `region_code`는 전국을 뜻하는 `KR`이다.

- **쓰기 전 확인**: 필요한 컬럼이 없거나, 좌표계가 EPSG:5186이 아니거나, 고친 도형이 비거나, 세 원본 중 하나라도 기존보다 20% 넘게 줄면 아무것도 쓰지 않고 멈춘다.
- **쓰기**: 세 테이블을 한 트랜잭션으로 쓴다. 파일에서 없어진 학교와 구역은 `is_active=false`로 두고, 연결은 파일과 똑같이 맞춘다.
- **학교를 보여줄 수 없는 구역**: 17개. 연계 파일에 행이 없는 구역 7개, 연결된 학교가 폐교나 휴교뿐인 구역 10개다. 대전교육청 구역은 없다.

조회는 `publicdata/schools.py`의 `find_assigned_elementary_school(building)`이 한다. 건물 도형 안의 한 점(ST\_PointOnSurface)이 들어가는 구역을 찾는다. 이 함수는 질문에 답할 근거로만 쓴다(7-7의 assigned\_elementary\_school). 건물 조회 응답과 패널에는 넣지 않는다.

| 경우 | 결과 | 대전 건물 수 |
| --- | --- | --- |
| 구역 안에 있음 | 구역 이름, 공동 구역 여부, 기준일, 학교 목록(직선거리 순) | 174,869 |
| 공동 구역 | 학교를 모두 돌려준다. 하나를 고르지 않는다 | 24,601(위 수에 포함) |
| 어느 구역에도 없음 | `None`. 가까운 구역으로 대신하지 않는다 | 401 |
| 구역은 있는데 학교가 없음 | `schools`가 빈 목록 | 0 |

대전 건물 635개는 충남 구역에 들어간다. 방동의 374개는 두마초 제한적 공동(일방) 구역이라 학교가 다섯 곳 나온다. 이름에 ‘일방’이 있는 구역은 기본 학교 말고 근처의 작은 학교도 고를 수 있다는 뜻이다. 그래서 공동 구역은 ‘배정된다’가 아니라 ‘다닐 수 있다’고 쓴다. 구역 이름은 안내문이 붙어 최대 114자까지 있으므로 답에는 학교 이름을 쓴다.

## 9. 비기능 요구사항

조회는 공개·빠름·단순하게, 배치는 추적 가능하게 만드는 것이 기준이다.

### 9-1. 보안·요청 제한

| 항목 | 규칙 |
| --- | --- |
| 사용자 인증 | 이메일·비밀번호 회원가입, DRF + JWT(SimpleJWT). 액세스 토큰 30분, 리프레시 토큰 14일(초기값). 리프레시 토큰은 갱신(`POST /api/auth/refresh`)할 때마다 새로 발급하고 이전 토큰은 블랙리스트에 넣는다(`ROTATE_REFRESH_TOKENS`, `BLACKLIST_AFTER_ROTATION`). 14일 안에 한 번이라도 갱신하면 로그인이 이어진다. 로그아웃(`POST /api/auth/logout`, 본문 `{"refresh": "..."}`)은 그 리프레시 토큰을 블랙리스트에 넣고, 액세스 토큰 없이 호출할 수 있으며, 이미 무효인 토큰이어도 204를 준다. 액세스 토큰은 만료까지(최대 30분) 남는다. 프론트는 여러 탭이 동시에 갱신해도 한 번만 갱신되게 탭 사이에서 갱신을 직렬화한다. 만료된 토큰 기록은 주간 정리 잡에서 지운다(5-1) |
| 비밀번호 재설정 | 메일 링크로 재설정한다. Django 기본 토큰 생성기(1회용), 유효 1시간(PASSWORD\_RESET\_TIMEOUT=3600). 요청은 가입 여부와 상관없이 같은 응답을 주고 DRF throttling으로 횟수를 제한한다. 재설정에 성공하면 그 사용자의 기존 리프레시 토큰을 모두 무효화한다. 메일 발송은 EMAIL\_BACKEND 환경 변수로 정하고 개발 기본은 콘솔 백엔드, 링크 주소는 FRONTEND\_BASE\_URL. 토큰은 로그에 남기지 않는다 |
| 비로그인 API | 검색·건물 조회·`insight`·레이어. IP당 분당 60회(`insight`)·30회(`search`), DRF throttling + Redis. DRF 기본 권한은 IsAuthenticated이고, 공개 API만 명시적으로 AllowAny로 연다 |
| 로그인 API | 리포트·즐겨찾기·메모·`/api/me/*`. 모든 조회·수정·삭제에 소유자 검사, 리포트 생성은 사용자별 하루 20건 |
| 관리자 API | MVP는 관리 명령(CLI)과 Django 관리자 화면(is\_staff)으로 대체. 웹 관리자 API와 IP 허용 목록은 만들지 않는다 |
| 비밀 값 | CDSE S3 키, 공공데이터포털·생활안전지도 키, JWT 서명 키는 `.env`(저장소 제외)로만 주입 |
| CORS | 프론트 도메인만 허용 |
| 출처 표기 | 위성 레이어에 ‘Contains modified Copernicus Sentinel data \[연도\]’, 배경지도에 ‘© OpenStreetMap contributors’, 항공사진에 제공처(예: 국토지리정보원), 범죄주의구간에 생활안전지도와 고지 문구(10-5). OSM 공식 타일 서버는 대량 사용을 제한하므로 공개 운영 전에 타일 제공 업체나 자체 타일 서버로 바꾼다 |
| 개인정보 | 회원가입 시 이메일만 수집하고 개인정보 처리방침·수집 동의를 받는다. 탈퇴 시 리포트·표시·폴더를 함께 삭제한다 |

### 9-2. 성능·캐시

| 항목 | 기준 |
| --- | --- |
| `insight` 응답 | 수치 p90 2초 이내(기획서 성공 지표) |
| 캐시 | Redis, 키 = (건물, 반경, 사용한 `raster_product` id 목록, 공공데이터 동기화 시각) → 새 결과 게시·동기화 때 자동으로 바뀜 |
| 인덱스 | `building.geom` GIST, `raster_product (product_type, period_start)` + `bbox` GIST, `change_area.geom` GIST, `trade (pnu, deal_ym)` + `geom` GIST, `crime_segment.geom` GIST, 거리 검색 컬럼의 geography 함수 인덱스, user\_building (user\_id, folder\_id), report (user\_id, building\_id, created\_at), favorite\_folder (user\_id, parent\_id) |
| COG 읽기 | 결과 COG는 로컬 디스크에 두고 내부 타일 512×512로 만들어 반경 창 읽기를 빠르게 한다 |

### 9-3. 로깅·모니터링

- 로그는 JSON 형식으로 남기고, API는 `request_id`, 배치는 `run_id`를 모든 줄에 포함한다(미구현: 지금은 Django 기본 로그).
- MVP 모니터링은 Django 관리자 화면의 `index_run`과 `areas status` 명령으로 한다(Flower는 넣지 않았다).
- 추적 지표: API p90·5xx 비율, 잡별 소요 시간, 결과 카탈로그 커버리지, 리포트 생성 대기 시간, 디스크 사용량, GPU 사용률.
- 알림 채널(슬랙 웹훅 또는 이메일)은 아직 정하지 않았고, 알림도 미구현이다.

### 9-4. 배포

| 컨테이너 | 역할 |
| --- | --- |
| `api` | Django + DRF(gunicorn gthread). 기본 워커 2개 × 스레드 4개로 요청을 최대 8개까지 동시에 처리하고, API\_WORKERS·API\_THREADS로 바꾼다. DB 연결도 그만큼(기본 최대 8개) 쓴다 |
| `beat` | Celery Beat, 단일 인스턴스만 실행 |
| `worker-io`, `worker-cpu`, `worker-gpu` | 큐별 Celery 워커(`worker-gpu`는 LLM 서버(Ollama 또는 vLLM)를 호출만 하므로 GPU 불필요) |
| `db` | PostgreSQL + PostGIS, 매일 `pg_dump` 백업(미구현, 추후 추가) |
| `redis` | 큐 브로커·캐시·잠금 |
| `titiler` | COG 타일 서버, COG 아카이브 볼륨 읽기 전용 마운트 |
| `vllm` | 선택(compose profile, NVIDIA GPU가 있을 때). 기본은 호스트에서 도는 로컬 Ollama |

`DEMO_MODE=True`면 `demo/fixtures/demo_snapshots.json`에 등록한 건물은 GPU·외부 API 없이 고정된 insight·리포트를 돌려준다(시연용). 프론트엔드 컨테이너는 아직 없다.

### 9-5. 테스트

| 종류 | 대상 |
| --- | --- |
| 단위 | 반사율 변환(오프셋 있음·없음), NDVI·NDBI, SCL 마스킹, 반경 마스크 통계(합성 데이터로 정답 비교), PNU 조립 |
| 통합 | 1타일·2장면의 작은 테스트 지역으로 수집 → 카탈로그 게시 → insight 응답까지 전 체인 실행 |
| 계약 | `insight` 응답을 JSON 스키마로 검증, `status`별 예시 고정 |
| 리포트 검증기 | 틀린 숫자·없는 키·금지어를 넣은 가짜 출력이 모두 거부되는지 |
| 외부 API | 녹화한 응답으로 목 처리, CI에서는 실제 호출 없음 |
| 권한·트리 | 다른 사용자의 리포트·표시·폴더 접근이 403인지, 폴더를 자기 하위로 옮기는 요청과 깊이 6 이상이 거부되는지, 폴더 삭제 시 건물이 상위로 옮겨지는지 |

## 10. 지도 레이어 구성

분석 결과와 함께 보여줄 수 있는 것은 모두 독립 레이어로 만들고, 레이어 목록을 DB 레지스트리로 관리한다. 프론트는 목록만 받아 그리므로, 새 WMS 레이어는 코드 수정 없이 행 추가로 붙는다. 화면 배치는 이후 UI 설계에서 정한다.

**역할 나누기**: 건물 패널은 정보만 보여주고, 지도에 보이는 것은 지도 위(레이어 버튼, 지도 범례, 비교 라벨)에서만 바꾼다. 패널에는 레이어를 켜고 끄거나 기간을 고르는 버튼을 두지 않는다.

### 10-1. 레이어 목록(MVP)

| 레이어 | 그룹 | 출처 | 형식 | 기본 표시 |
| --- | --- | --- | --- | --- |
| 배경지도 | 기본 | OpenStreetMap(일반 지도) / 항공사진 영상지도 API(건물 확대, 줌 16 이상 기본, 10-5. 아직 레이어 등록 전) | 래스터 타일 | 켜짐 |
| 건물 풋프린트 | 기본 | 자체(PostGIS) | 벡터 타일 | 켜짐 |
| 내 표시 건물(즐겨찾기·색상·라벨·메모) | 내 건물 | 자체(`user_building`), 로그인 사용자 본인 것만 | GeoJSON | 로그인 시 켜짐 |
| 분석 반경(500m·1km) | 분석 | 자체 | GeoJSON | 건물 선택 시 |
| 녹지 마스크 | 환경 | 자체 결과 COG → TiTiler(줌 15 이하, 10m) | 래스터 타일 | 꺼짐 |
| 개발 징후 구역 | 개발 | 자체(`change_area`) | GeoJSON | 켜짐 |
| 위성 영상 비교(이전·이후) | 개발 | 자체 COG → TiTiler(동네 단위, 10-5) | 래스터 타일(스와이프) | 꺼짐 |
| 실거래 위치 | 시세 | 자체(`trade`) | GeoJSON 포인트 | 꺼짐 |
| 범죄 발생 밀도 등급(제공처 레이어: 범죄주의구간(전체)) | 안전 | 생활안전지도 WMS `A2SM_CRMNLHSPOT_TOT` | 외부 WMS(중계) | 꺼짐 |

‘개발 징후 구역’은 건물별 `insight.change.periods[].areas`로만 주고, ‘실거래 위치’는 지도 범위로 거래 지점을 돌려주는 API가 아직 없어 레이어 정의만 있다. 이 API가 생기기 전까지는 /api/layers 목록 응답에서 뺀다(레지스트리 행은 남겨 두고, API가 생기면 다시 보인다).

2단계 후보는 범죄주의구간 유형별(살인·강도·성폭력·절도·폭력) 레이어와, 생활안전지도의 다른 치안·교통 레이어다. 같은 WMS 서비스의 레이어는 레지스트리 행만 추가하면 된다.

### 10-2. 레이어 레지스트리(`map_layer`)

| 컬럼 | 내용 |
| --- | --- |
| `id`, `name`, `group`, `order` | 식별자, 표시 이름, 그룹(기본·분석·환경·개발·시세·안전), 정렬 순서 |
| `source_type` | `vector_tile` · `geojson` · `titiler` · `wms` · raster\_tile(OSM, 항공사진 영상지도) |
| `source_params` (JSONB) | WMS는 서비스 URL·`LAYERS`·`STYLES`·`FORMAT`·`TRANSPARENT`, TiTiler는 COG 경로·컬러맵 |
| `min_zoom`, `max_zoom`, `opacity`, `default_visible` | 표시 규칙 |
| `legend` (JSONB) | 범례 항목 `[{no, label, color}]`. 범죄주의구간은 범례 JSON의 `LGD_NO`·`LGD_NM`·`IMAGE`를 저장 |
| `notice` | 레이어와 함께 표시할 고지. 범죄주의구간은 범례 JSON의 `WARN` 문구 그대로 |
| `attribution` | 출처 표기(예: 경찰청·생활안전지도, Copernicus Sentinel) |
| `synced_at` | `레이어 정보를 마지막으로 갱신한 시각(seed_map_layers, 위성 레이어는 catalog_publish 때 갱신. 범례는 고정 파일`) |

이 밖에 `slug`(고정 식별자. `seed_map_layers`가 이 값으로 행을 찾아 덮어쓴다. 다시 실행해도 catalog\_publish가 채운 regions는 그대로 두고, --dry-run으로 바뀔 값만 미리 볼 수 있다)와 `kind`(`background` · `analysis`)가 있다. `/api/layers` 응답의 `source_params.regions`에는 지역별 타일 주소·계절·출처가 목록으로 들어간다(위성 레이어인 녹지 마스크·위성 영상 비교만 채워지고 나머지는 빈 목록). 위성 영상 비교의 각 지역에는 과거 영상 목록 compare(\[{year, season, tile\_url, attribution}\], 최신 연도부터)가 더 붙는다. 1·2·3년 전 같은 계절 결과 가운데 게시된 것만 넣으며, DB에 저장하지 않고 조회할 때 계산한다. 다른 레이어의 compare는 빈 목록이다.

위성 타일 주소(`regions[].tile_url`, `compare[].tile_url`, `insight.change.tiles`)는 DB에 저장하지 않고 조회할 때 `TITILER_PUBLIC_URL`로 만든다. 그래서 주소를 바꾸면 레이어는 바로, insight는 1시간 캐시가 지난 뒤에 새 주소로 나온다. 개발 환경의 값은 `/titiler`이고 Vite 프록시가 TiTiler로 넘겨서, 같은 와이파이의 휴대폰에서도 위성 영상이 보인다. 지역은 저장된 연도·계절의 게시된 결과 가운데 가장 나중에 만든 것을 쓰고, 그런 결과가 없으면 regions에서 뺀다.

레이어의 `notice`는 사용자 화면(고지 상자, 레이어를 켤 수 없는 이유)에 그대로 나가므로 사용자가 알아야 할 내용만 해요체로 적고, 없으면 null로 둔다. 범죄주의구간만 경찰청 범례 API의 WARN 원문을 그대로 쓴다(제공처 요구 문구라 '위험' 단어 금지의 예외). 지워진 regions는 `resync_cog_layers`(기본 dry-run, `--apply`로 실행)로 이미 게시된 최신 결과물에서 되살린다.

### 10-3. 외부 WMS 중계

브라우저가 생활안전지도를 직접 호출하면 인증키가 노출되므로, API 서버가 XYZ 타일 주소로 중계한다.

| 항목 | 규칙 |
| --- | --- |
| 엔드포인트 | `GET /api/layers` (레지스트리 목록), `GET /api/layers/{id}/tiles/{z}/{x}/{y}.png` (외부 WMS 중계) |
| 변환 | z/x/y를 EPSG:3857 BBOX로 바꿔 256×256 `GetMap` 호출(생활안전지도 EPSG:3857 지원 확인됨), 서버에서 인증키 추가 |
| 캐시 | 디스크 타일 캐시, TTL 30일(원천 데이터가 연 1회 갱신). 임시 파일에 쓴 뒤 바꿔 넣고, 저장에 실패해도 받아 온 타일은 돌려준다. `safety_sync` 때 비움 |
| 장애 시 | 원천 오류면 투명 타일을 반환하고 레이어에 ‘일시적으로 불러올 수 없음’ 표시 |

레이어 표시와 별도로, 리포트용 범죄 지표(8-5)는 같은 데이터를 GetFeatureInfo로 수집한 밀도 구역(`crime_segment`)으로 집계한다.

### 10-4. 내 표시 건물 스타일

사용자가 표시한 건물은 공용 건물 레이어 위에 별도 레이어로 그린다. 사용자당 표시 건물 수가 많지 않으므로 벡터 타일 대신 지도 범위(bbox)로 GeoJSON을 받고, 저장하면 해당 피처만 즉시 갱신한다.

| 상태 | 지도 표현 |
| --- | --- |
| 즐겨찾기만 | 건물 외곽선 강조 + 기본 즐겨찾기 색으로 채움 |
| 색상 지정 | 지정 색으로 채움(불투명도 0.5), 즐겨찾기보다 우선 |
| 라벨 있음 | 건물 위에 라벨 텍스트 표시(줌 16 이상, 겹치면 OpenLayers decluttering으로 정리) |
| 메모만 | 작은 메모 아이콘, 내용은 건물 선택 시 상세에서 표시 |
| 리포트 있음 | 리포트 개수 배지(상세에서 목록 열람) |
| 폴더 색상만 있음 | 건물 색이 없으면 가장 가까운 상위 폴더의 색을 물려받음(건물 색 > 폴더 색 > 기본 즐겨찾기 색) |
| 폴더 숨김 | 그 폴더와 하위 폴더의 건물을 지도에서 숨김(목록에는 남음), is\_hidden으로 저장해 기기 간 유지 |

색상 팔레트는 디자인 시스템의 오방색 8색으로 확정했다: 청색 #4f6d8a · 적색 #b4584a · 황색 #c9a447 · 백색 #ece8df · 흑색 #4a4540 · 녹색 #6e8b5e · 홍색 #c98a8f · 자색 #7e6a8c(이 순서, 기본색은 청색). 값은 소문자 hex로 저장하고, 받은 값도 소문자로 바꿔 검사한다. 화면에서는 색 옆에 이름을 함께 보여주거나 스크린리더가 이름을 읽게 한다. 아이콘·배지의 지도 위 모양은 지도 톤 정리(D-3) 때 확정한다.

### 10-5. 영상 표시 규칙(항공사진과 위성)

건물 폴리곤 단위 확대가 기본 화면이므로, 화면에 보이는 영상과 계산에 쓰는 영상을 나눈다. Sentinel-2(10m)는 폭 20m 건물이 픽셀 2개라 건물 확인용으로 쓸 수 없다.

| 역할 | 데이터 | 표시 범위 |
| --- | --- | --- |
| 건물 확대 배경 | 항공사진 영상지도 API(브이월드 또는 국토지리정보원 WMTS). | 줌 16 이상 기본 배경, 사용자가 일반 지도와 전환(예정: 아직 레이어 등록 전) |
| 녹지율·변화 계산 | Sentinel-2(10m) | 계산에만 사용 |
| 위성 레이어(트루컬러, 녹지 마스크) | Sentinel-2 COG | 줌 15 이하 보조 레이어, 레이어 이름에 ‘10m 해상도’ 표시 |
| Before/After | Sentinel-2 트루컬러(같은 계절끼리) | 동네 단위. 레이어 ‘위성 영상 비교(이전·이후)’를 켜서 본다(아래 규칙) |

- **정사영상 다운로드(보류)**: 국토정보플랫폼의 최신 정사영상 TIFF를 `data/raw/ortho/{지역}/`에 넣으면 COG로 변환·모자이크해 고정 배경으로 쓴다. 시연용 지역(대전)만 받고, 나머지는 API를 쓴다. Sentinel-2 파이프라인과 별개의 ‘표시용 영상 적재’로 단순하게 둔다. 지금은 하지 않는다. 정사영상은 빠진 구역이 많고 수작업 수집이라, 배경은 영상지도 API(브이월드 등)만 쓴다.
- **위성 영상 비교**: 레이어로만 켜고 끈다. 건물을 고르지 않아도 켤 수 있고, 건물 패널에는 비교 버튼을 두지 않는다. 경계선 왼쪽이 이전, 오른쪽이 이후다. 지도 위 두 라벨을 누르면 각각 연도를 고른다. 메뉴는 최신 연도가 맨 위이고, 이전에는 가장 최신을, 이후에는 가장 오래된 것을 뺀 연도를 보여준다. 이전은 늘 이후보다 옛날이다. 순서가 어긋나는 연도를 고르면 반대쪽을 영상이 있는 바로 옆 연도로 옮긴다(예: 이전 2025·이후 2026에서 이후를 2024로 고르면 이전은 2023). 고른 두 연도 중 하나라도 없는 지역은 비교하지 않고 최신 영상만 보여준다. 연도 목록은 지도 중심이 있는 지역을 기준으로 한다. 켤 때 건물을 골랐고 개발 징후가 있으면 지도 범례에서 고른 기간의 두 연도로 시작하고, 아니면 이전은 가장 최근 과거 연도, 이후는 최신 연도다. 켠 채 기간을 바꾸면 두 연도도 따라가고, 기간이 그대로면 직접 고른 연도를 바꾸지 않는다. 경계선은 보이는 지도의 가운데(건물 패널에 가린 부분 제외)에서 시작한다. 건물을 바꾸거나 패널을 닫아도 유지하고, 레이어를 끄면 연도와 경계선 위치를 처음으로 되돌린다.
- **시점 차이 안내**: 항공사진은 최신 한 장(보통 1\~2년 전)이므로, 촬영일을 표시하고 ‘항공사진 촬영 시점과 위성 분석 기간은 다를 수 있음’을 안내한다.
- **출처 표시**: 레이어별 출처는 `map_layer.attribution`에 넣고 지도 출처 표시로 보여준다(예: ‘출처: 국토지리정보원’, ‘Contains modified Copernicus Sentinel data’, ‘© OpenStreetMap contributors’). 전체 목록과 공공누리 정식 문구는 데이터 출처 페이지와 README에 둔다.
- **확장 후보(지금 범위 밖)**: 여름철 변화 감지 Sentinel-1(SAR) 보완(기획서 로드맵 10단계), 야간광(VIIRS) 분석, 항공사진 물체 탐지(EO), 과거 연도 정사영상으로 건물 단위 전후 비교.

### 10-6. 개발 징후 표시와 지도 범례

| 자리 | 보여주는 것 |
| --- | --- |
| 요약 칸 | 활발·보통·적음 한 단어(6-2의 `activity_level`)와 최근 기간. 고른 기간을 바꿔도 바뀌지 않는다 |
| 패널의 개발 징후 카드 | ‘최근 3년 동안 반경의 약 19%가 바뀌었어요’ 한 줄과 기간별 가로 막대 3줄. 읽기 전용이다. 세 기간 모두 없으면 ‘최근 3년간 큰 변화가 없었어요’ |
| 지도 범례 | 개발 징후 구역의 색과 기간 드롭다운. 메뉴에는 변화가 있는 기간만 비율과 함께 넣고, 하나뿐이면 글자만 보여준다 |
| 지도 구역 | 범례에서 고른 기간의 구역을 모두. 위성 영상 비교 중에는 사진을 가리지 않게 테두리만 그린다 |

- **막대 길이**: 막대 끝은 5%와 세 기간 중 가장 큰 비율 가운데 큰 값이다. 조금만 바뀐 곳의 막대가 꽉 차 보이지 않게 한다.
- **기본 기간**: 변화가 있는 가장 최근 기간. 건물을 바꾸면 기본으로 돌아가고, 반경을 바꿔 고른 기간에 변화가 없어지면 기본을 쓴다. 비교 사진의 연도를 바꿔도 구역은 그대로 두어, 그 전에는 그 자리가 어땠는지 볼 수 있게 한다.
- **지도 범례 상자**: 지도 왼쪽 아래에 하나만 두고, 켜진 레이어(개발 징후 구역, 범죄 발생 밀도 등급)를 한 줄씩 쌓는다. 이름은 왼쪽, 값은 오른쪽 끝에 맞춘다. 높이는 PC 한 줄 30px(레이어 버튼과 같음)·두 줄 52px, 모바일 26px(비교 라벨과 같음)·44px이다. 왼쪽 선은 검색창, 출처와 맞춘다(모바일은 검색창, 비교 라벨과).
- **쌓는 순서**: 배경지도 → 녹지·범죄 등급 → 건물 → 내 표시 건물 → 비교 사진 → 선택한 건물·반경·개발 징후 구역.

## 11. 다지역 확장 구조

지금은 대전만 서비스하지만, 다른 시도를 ‘추가’(동시 서비스)할 수 있게 지역을 데이터로 관리한다. 시도 코드는 사람이 입력하지 않고 전국 법정구역 파일(`AL_D001_00_*.zip`)에서 읽는다.

### 11-1. 서비스 지역(`service_area`)

| 컬럼 | 내용 |
| --- | --- |
| `sido_code`(PK) | 시도 코드. 법정구역 SIG 레이어 A1의 앞 2자리 |
| `name` | 시도 이름. A2의 첫 단어 |
| `enabled` | 정기 배치 대상 여부. 추가 직후에는 false, 경계·건물 적재가 끝나면 sync가 true로 바꾼다 |
| `grid`, `bbox` | 위성 격자(EPSG:32652, 10m)와 검색 범위(EPSG:4326). 지역을 추가할 때 한 번 계산해 저장하고 이후 다시 계산하지 않는다 |

격자 계산 규칙: 시도 경계를 32652로 변환 → 범위에 500m 여유 → 60m 배수로 바깥 스냅해 `grid` 저장 → 그 범위를 4326으로 되돌려 `bbox` 저장. 위성 결과가 쌓인 뒤 격자가 바뀌면 계절 간 픽셀이 어긋나므로 자동 재계산은 하지 않는다.

### 11-2. 지역별로 나뉜 데이터

| 대상 | 지역 구분 방법 |
| --- | --- |
| `building` | `bjd_code` 앞 2자리. 소프트 삭제는 같은 시도 안에서만 하고, 파일의 지역과 지정한 지역이 다르면 적재를 거부한다 |
| `raster_product` | `region_code` 컬럼(재계산 키·COG 경로에 포함). 합성 결과는 시도 경계 밖을 nodata로 잘라 이웃 지역 COG와 겹치지 않게 한다(반경 통계 이중 계산 방지) |
| `satellite_scene` | `(scene_id, region_code)` 유일. 같은 장면도 지역별로 따로 COG를 만든다 |
| `crime_fetch_progress` | `(cell_id, region_code)` 유일 |
| `crime_segment` | 지역 컬럼 없음(전국 공유). 정리는 시도 경계 폴리곤 안이면서 이번 실행에서 받지 않은 구간만 |
| school, school\_zone, school\_zone\_school | 지역 컬럼 없음(전국 공유). 전국을 한 번에 적재한다(8-8) |
| `trade`, `region_stat` | 각각 `sgg_code`, `region_code`로 이미 구분됨 |
| 잠금·`index_run` | 시도 코드 기반 키(예: `30`, `30:2026:summer`) |

### 11-3. 지역 추가 절차(`areas` 명령)

- **대화형 메뉴**: `./scripts/areas.sh`(PowerShell은 `areas.ps1`). 사용 중인 지역의 단계별 ✓/✗와 추가 가능한 지역 목록을 보여주고, 번호를 고르면 등록 → `sync --dry-run` 결과 → ‘지금 실행 / 백그라운드 / 취소’ 순서로 진행한다.
- **하위 명령**: `list`, `status`, `available`, `add`, `enable`, `disable`, `sync [--area 코드] [--dry-run] [--background]`, `logs 코드`.
- **sync 단계**: 경계 → 건물 → 실거래(24개월) → 위성(13계절) → 범죄. 완료 여부는 실제 데이터로 판단하고, 끝난 단계·달·계절은 건너뛴다. 파일·키·설정이 없으면 안내 후 그 단계만 skipped로 두고, 한 단계가 실패해도 다음 단계를 진행한다. 건물이 없으면 실거래도 건너뛴다(거래 위치가 건물 중심점이므로).
- **사람이 직접 받는 파일**: 그 지역의 건물 파일(`AL_D010_{시도}_*.zip`)뿐이다. 경계는 전국 법정구역 파일 하나로 해결된다.

### 11-4. 정기 배치

실거래·위성 수집·계절 합성·범죄 동기화는 디스패처 태스크가 `enabled`이면서 경계·격자가 준비된 지역을 돌며 지역별로 실행한다. 준비되지 않은 지역은 경고만 남기고 건너뛴다. 등록 명령은 `seed_trade_schedule`, `seed_collect_schedule`, `seed_season_schedule`, `seed_safety_schedule`, `seed_cleanup_schedule`이다.

### 11-5. 남은 한계

- 위성 격자는 UTM 52존(EPSG:32652) 기준이라, 동경 126° 서쪽(백령도, 신안 섬 등)은 거리 왜곡이 커진다. 내륙은 문제없다.

## 12. 프론트엔드 상태 관리

상태는 종류에 따라 한 곳에만 둔다. 서버 데이터는 TanStack Query, 링크로 다시 열 수 있어야 하는 선택은 URL 쿼리, 화면 상태는 Zustand, 로그인 세션은 `src/api/session.ts`다. 같은 값을 두 곳에 복사해 두지 않는다.

### 12-1. 어디에 두나

| 종류 | 둘 곳 | 지금 들어 있는 값 | 규칙 |
| --- | --- | --- | --- |
| 서버 데이터 | TanStack Query(기능별 `queries.ts`의 `queryOptions`) | insight, 건물 검색, 레이어 목록, 리포트 목록·상세, 즐겨찾기·폴더, 내 표시 건물 | 응답을 스토어나 컴포넌트 상태에 복사하지 않는다. `queryFn`은 TanStack이 주는 `signal`을 `apiFetch`에 넘긴다 |
| 링크로 다시 열 선택 | URL 쿼리 | `b`(건물 id), `r`(반경 500·1000, 기본 500), `report`(리포트 id) | 새로고침·링크 공유로 같은 화면이 열린다. 건물·리포트 열기는 뒤로 가기로 돌아갈 수 있게 기록을 남기고, 반경 변경과 리포트 닫기는 기록을 바꿔 쓴다(replace) |
| 화면 상태 | Zustand | 열린 떠 있는 패널(레이어·내 건물 중 하나), 레이어 켜짐, 폴더 필터, 지도 중심·확대, 건물 패널 접힘, 위성 영상 비교의 두 연도와 경계선 위치, 개발 징후에서 고른 기간, 알림, 선택 경위(지도 클릭인지) | 새로고침하면 초기값으로 돌아가도 되는 값만 둔다. 저장소(localStorage)에 남기지 않는다 |
| 로그인 세션 | `src/api/session.ts` | 리프레시 토큰(localStorage), 액세스 토큰(메모리, 탭마다 따로), 이메일 | 9-1. 다른 탭의 변경은 storage 이벤트로 다시 읽는다 |
| 한 컴포넌트 안 | React state | 입력 중인 글자, 열린 메뉴 | 다른 컴포넌트가 읽지 않으면 스토어로 올리지 않는다 |

Zustand 스토어는 그것을 쓰는 기능 폴더(`features/<기능>`)에 둔다. 여러 기능이 같이 읽는 스토어만 `src/stores/`에 둔다. 기능끼리는 서로 import하지 않기 때문이다(예: 레이어 켜짐은 지도·건물·즐겨찾기가 함께 읽고, 열린 패널 하나는 레이어 패널과 내 건물 패널이 서로 닫는다).

### 12-2. 서버 데이터 규칙

| 항목 | 규칙 |
| --- | --- |
| 기본값 | 창으로 돌아올 때 다시 받지 않는다. 4xx는 재시도하지 않고, 그 밖의 오류는 한 번 재시도한다 |
| 신선도 | insight 5분, 건물 검색 1분, 레이어 목록 30분. ready·failed 리포트 상세는 다시 받지 않는다 |
| 폴링 | 생성 중인 리포트 상세는 2초로 시작해 10초까지 늘리며 받는다(6-4). 리포트 목록은 생성 중인 항목이 있을 때만 10초마다 받는다 |
| 수정 뒤 | 바뀐 리소스의 쿼리 키 접두사로 무효화한다. 삭제한 대상의 쿼리는 지워서(remove) 없는 id로 다시 요청하지 않게 한다 |
| 사용자별 쿼리 | 로그인 여부로 응답이 달라지는 쿼리(insight의 `my`, 리포트, 즐겨찾기, 내 표시 건물)는 사용자별 표시(`userScopedQueryMeta`)를 단다. 로그아웃하면 비로그인 상태로 다시 받고(reset), 로그인이나 세션 복원이 끝나면 다시 받는다(invalidate) |

### 12-3. 로그아웃 때 정리

'방금 로그아웃됨' 판정은 `onLoggedOut` 한 곳에서만 한다. 버튼 로그아웃, 갱신 실패, 다른 탭의 로그아웃이 모두 여기로 모인다. 구독하는 쪽은 사용자별 쿼리 다시 받기, 폴더 필터 초기화와 내 건물 패널 닫기, 알림 비우기다. 로그인 사용자의 화면 상태를 새로 만들면 여기에 정리를 같이 붙인다.

### 12-4. 모바일 시트와 뒤로 가기

폭 768px 미만에서는 건물 패널이 아래 시트가 된다. 시트는 닫힘 · 절반 · 전체 세 단계이고, 건물을 고르면 절반으로 열린다.

| 항목 | 규칙 |
| --- | --- |
| 단계 전환 | 손잡이와 이름 줄(전체에서는 머리 줄)을 위로 쓸면 한 단계 위, 아래로 쓸면 한 단계 아래(절반에서 아래 = 닫힘, 선택 해제). 세로 24px 넘게 움직이거나, 8px 이상 움직이고 놓는 속도가 0.5px/ms 이상이면 쓸기로 본다. 그 밖은 누르기다. 손잡이 누르기는 절반 ↔ 전체. 시트는 손가락을 따라 움직이지 않고 정해진 단계로 240ms 미끄러진다 |
| 열기와 내용 바꾸기 | 닫혀 있던 시트를 열 때만 아래에서 올라온다. 열린 채 다른 건물을 고르면 애니메이션 없이 내용만 바꾸고, 단계는 그대로, 내용 스크롤은 맨 위로 되돌린다 |
| 내용 스크롤 | 절반·전체 모두 내용은 스크롤된다. 내용을 쓸어도 시트는 움직이지 않는다. 다만 전체에서 내용이 맨 위일 때 아래로 쓸면 절반으로 내려온다 |
| 위치 | 시트 상자는 늘 화면 높이이고 위치는 transform 하나로만 정한다(높이 애니메이션 없음). 화면 높이는 지도 영역 실측값 |
| 레이어·내 건물 패널 | 오른쪽 버튼 묶음 왼쪽에 뜨고, 시트가 열려 있으면 시트를 덮지 않는 높이에서 안쪽 스크롤한다. 같은 버튼, 패널 바깥, 지도 빈 곳을 누르거나 건물을 고르면 닫힌다. 바깥을 눌러 닫을 때도 누른 동작은 그대로 일어난다. 데스크톱은 건물을 골라도 패널을 열어 둔다. 레이어 줄은 높이 44px로 사이 간격 없이 붙인다. ‘내 표시 건물’의 로그인 안내는 비로그인일 때만 보여준다 |
| 검색 결과 | 검색 바 바로 아래에 검색 바와 같은 폭으로 뜬다. 높이는 내용만큼, 최대 화면의 절반이고 시트가 열려 있으면 시트를 넘지 않는다. 결과가 뜨면 기록을 한 칸 쌓아(mobileSearchOpen) 뒤로 가기가 결과부터 닫는다. 결과가 다른 이유로 닫히면 그 칸도 뺀다. 검색 칸을 누르면 열려 있던 레이어·내 건물 패널은 닫히고, 이미 선택된 검색 칸을 다시 누르면 결과가 다시 뜬다 |
| 뒤로 가기 | 전체 높이와 레이어·내 건물 패널은 주소를 바꾸지 않고 기록만 한 칸 쌓아 연다: navigate(현재 경로, { state }). 지금 열린 층은 location.state에서 읽고, 닫을 때는 navigate(-1)로 돌아간다. 레이어 ↔ 내 건물 전환은 기록을 바꿔 쓴다(replace). 절반 ↔ 닫힘은 건물 선택(b)의 URL 기록을 쓴다 |
| 패널이 열린 채 기록 바꾸기 | 건물 선택·해제, 반경, 시트 전체 펼치기, 리포트 열기·닫기는 모두 `useMobileFloatingPanelClose`를 거친다. 패널이 열려 있으면 새 칸을 쌓지 않고 패널 칸을 바꿔 쓰며(replace) 패널을 닫는다. 그래서 뒤로 가도 닫은 패널이 다시 열리지 않는다 |
| 반경 보존 | 층을 닫으며 앞 기록으로 돌아갈 때 반경(r)이 되돌아가지 않게, 돌아간 뒤 지금 반경으로 다시 맞춘다(replace) |
| 지도 맞추기 | 건물·반경·시트 보이는 높이가 바뀔 때만 다시 맞춘다. 반경을 바꾸면 새 반경의 데이터가 온 뒤에 맞춘다. 같은 조건의 데이터를 다시 받는 것만으로는 맞추지 않는다. 검색·내 건물로 고르면 시트 높이가 정해진 뒤 한 번만 맞춘다. 지도 클릭으로 고른 건물은 반경을 바꾸기 전까지 맞추지 않고, 가려졌을 때만 아래 규칙으로 옮긴다. 전체 높이에서도, 전체 → 절반으로 내려올 때도 맞추지 않는다 |
| 가려진 건물 보이기 | 지도에서 누른 건물이 시트나 가장자리에 가리면 줌은 그대로 두고 보일 만큼만 한 번 옮긴다. 이미 다 보이면 움직이지 않는다. 가장자리에서 24px, 시트 위에 떠 있는 것(출처, 지도 범례, 위성 비교 라벨) 중 가장 위의 것에서 12px을 띄운다. 건물을 고른 뒤 개발 징후 레이어의 출처가 붙어 글자가 늘어나므로 출처 한 줄 높이를 미리 더 비운다 |
| 건물 위치로 이동 | 시트 머리의 핀 모양 버튼(44px). 절반에서는 × 왼쪽, 전체에서는 오른쪽 끝에 둔다. 누르면 줌은 그대로 두고 건물을 보이는 지도의 가운데로 옮긴다. 전체 높이에서 누르면 먼저 절반으로 내린다 |
| 위성 영상 비교 | 경계선은 검색 바 아래부터 시트 위 가장자리까지 긋고 손잡이는 그 가운데에 둔다. ‘이전’·‘이후’ 라벨은 지도 아래 양 끝에 같은 높이로 두고, 연도 메뉴는 라벨 위로 열어 시트를 덮지 않는다(항목 높이 44px). 시트가 전체 높이면 모두 숨긴다 |
| 고지 | 레이어 고지(notice)는 지도 위에 띄우지 않고 레이어 패널의 해당 줄과 건물 시트의 범죄 단에만 둔다. 지도 아래에는 출처, 지도 범례(10-6), 위성 비교 시점 라벨만 두고, 모두 시트 위 가장자리를 따라가다 시트가 닫히면 화면 아래로 돌아간다 |

### 12-5. 지도 밖 화면의 모바일 모양

모바일 전용 컴포넌트는 지도 화면에만 둔다. 로그인·회원가입·비밀번호 찾기·재설정·마이페이지는 데스크톱과 같은 컴포넌트에 반응형 클래스로만 차이를 둔다.

| 항목 | 규칙 |
| --- | --- |
| 헤더 | 모바일에서 지도와 인증 화면(로그인·회원가입·비밀번호 찾기·재설정)은 헤더가 없다. 마이페이지는 같은 헤더가 지도 검색 바와 같은 모양의 48px 바(뒤로 + 화면 이름)가 된다 |
| 인증 화면 | 네 화면이 `AuthScreenLayout` 하나를 쓴다. 산수화는 PC와 모바일 모두 같은 파일을 화면 전체에 왼쪽 아래 기준으로 깔고, 폼을 스크롤해도 움직이지 않는다. 모바일은 그 위에 최대 400px 상자를 가운데 둔다. 화면 폭이 768px을 넘나들어도 입력한 값이 남는다 |
| 보던 지도로 돌아가기 | 지도에서 로그인으로 갈 때 보던 주소를 `redirect`에 싣고, 로그인·회원가입·비밀번호 찾기 사이를 오가도 유지한다. 로그인에 성공하거나 폼 상자 오른쪽 위의 ×(모바일만, 화면 낭독기 이름 '지도로 돌아가기')를 누르면 보던 건물과 반경이 다시 열린다. `redirect`가 지도 주소가 아니면 ×는 `/`로 간다 |
| 마이페이지에서 돌아가기 | 앱 안에서 들어왔으면 앞 기록으로 돌아가고, 주소로 바로 열었으면 `/`로 간다 |

### 12-6. PC 건물 패널 접기

폭 768px 이상에서는 건물 패널을 머리줄 한 줄로 접어 지도를 넓게 볼 수 있다. 접기는 화면 모양만 바꾸고 선택은 건드리지 않는다.

| 항목 | 규칙 |
| --- | --- |
| 여닫기 | 머리줄의 × 왼쪽 최소화 버튼으로 접고, 접힌 줄의 이름이나 펼치기 버튼으로 편다. 리포트 화면에서도 같다. ×는 접기와 달리 선택을 푼다 |
| 접힌 줄 | 오른쪽 위 제자리에 왼쪽 검색창·버튼과 같은 높이(30px, 테두리 포함)로 둔다. 펼친 패널의 머리줄도 같은 높이이고, 접고 펴도 버튼 자리가 움직이지 않는다. 폭은 280px이고 좁은 창에서는 220px까지 줄인다. 건물 이름을 보여주고, 이름이 없으면 주소에서 시·도와 시·군·구를 뺀다(예: 둔산동 1240). 동 이름은 12-7을 따른다 |
| 그대로 두는 것 | 건물, 반경, 켜 둔 레이어, 주소(URL), 방문 기록, 스크롤 위치, 입력 중인 글자, 열어 둔 리포트. 본문은 언마운트하지 않고 숨긴다 |
| 지도 | 접거나 펴는 것만으로 움직이지 않는다. 접힌 채 검색이나 내 건물로 고르면 패널 폭을 빼지 않고 맞춘다. 확대·축소 버튼은 접힌 줄 아래로 내린다 |
| 건물 위치로 이동 | 접힌 줄과 펼친 건물 패널의 머리줄에 핀 모양 버튼을 둔다(리포트 머리줄에는 없음). 누르면 반경 원이 보이는 지도 안에 다 들어오게 옮긴다. 지도 맞추기와 같은 함수(fitMapToRadiusGeometry)를 쓰고, 선택과 접힘은 바꾸지 않는다 |
| 다른 건물 고르기 | 접힌 채로 두고 이름만 바꾼다. 리포트 완료 알림의 열기를 누르면 편다 |
| 초기화 | 선택이 풀리거나 새로고침하면 다음 건물은 펼친 상태로 시작한다 |

### 12-7. 검색 목록과 건물 제목

검색은 결과 목록과 건물 목록 두 단계다. PC와 모바일이 같은 컴포넌트를 쓴다.

| 항목 | 규칙 |
| --- | --- |
| 결과 한 줄 | 건물이 둘 이상이면 이름과 주소, 오른쪽에 ‘건물 22개’와 화살표. 하나면 이름 + 동 이름, 아래에 주소. 이름이 없으면 주소가 제목이고 아래에 동 이름·용도·층수 중 있는 것 |
| 묶음 열기 | 건물을 고르지 않고 같은 상자의 내용만 건물 목록으로 바꾼다. 스크롤은 맨 위로. 맨 위에 ‘‹ 이름, 주소’ 줄을 붙여 두고, 누르면 결과 목록의 원래 자리로 돌아간다 |
| 건물 한 줄 | 동 이름(없으면 용도), 아래에 용도·층수·연면적 중 있는 것 |
| 결과 목록부터 다시 | 검색어를 바꾸거나 목록을 닫았다가 열면 결과 목록부터 보여준다 |
| 검색창 글자 | 검색으로 고른 건물이 선택돼 있는 동안만 그 이름을 남긴다. 뒤로 가기, 지도 클릭, 패널 닫기로 선택이 바뀌면 비우고, 앞으로 가기로 돌아와도 되살리지 않는다. 직접 입력한 글자는 선택이 바뀌어도 지우지 않는다 |
| 키보드 | 화살표와 Enter가 두 목록에서 된다. 건물 목록에서는 화살표로 고른 뒤에만 Enter가 선택한다. Esc는 건물 목록 → 결과 목록 → 닫기 |
| 모바일 뒤로 가기 | 건물 목록은 기록을 쌓지 않는다. 뒤로 가기는 검색 전체를 닫는다 |
| 동 이름 붙이기 | ‘주건축물’로 시작하거나 이름이 이미 그 동 이름으로 끝나면 붙이지 않는다. 검색, 패널, 내 건물 목록이 `dongName.ts`를 같이 쓴다 |
| PC 큰 제목 | 이름(없으면 전체 주소) + 동 이름. 길면 줄을 바꾸고, 한 낱말이 한 줄에 다 안 들어가면 낱말 중간에서도 바꾼다. 리포트 제목도 같다 |
| 한 줄 제목 | PC 접힌 줄, 모바일 시트 머리, 내 건물 목록(라벨이 있으면 라벨만). 이름이 없으면 시·도와 시·군·구를 뺀 주소. 폭이 모자라면 이름만 말줄임하고 동 이름은 남긴다 |
