# 지관(地官, JIGWAN)

**건물 하나를 고르고 궁금한 걸 물으면, 데이터와 위성사진을 근거로 답해 주는 서비스**

지관은 조선 시대에 집터와 묏자리를 봐 주던 사람이다. 그 일을 위성사진과 공공데이터로 한다.

부동산 앱은 가격과 단지 정보를 잘 보여 주지만, 이 건물 주변이 어떻게 바뀌고 있는지는 알려 주지 않는다. 정보는
여러 사이트에 흩어져 있고, 찾아도 내 상황에 무슨 뜻인지 알기 어렵다. 지관은 건물 둘레 500m와 1km의 정보를 한
화면에 모으고, 사람마다 다른 질문에 답하려고 만들고 있다.

전국용 서비스이고, 지금은 **대전**(건물 175,270동)에서 먼저 돌려 보고 있다.

## 할 수 있는 것

| 기능 | 내용 |
| --- | --- |
| 건물 찾기 | 지도에서 누르거나 주소와 건물 이름으로 검색 |
| 녹지 | 반경 안 녹지 비율, 지역 평균과 비교, 3년 동안의 계절별 변화 |
| 개발 징후 | 최근 3년 사이 땅이 크게 바뀐 곳을 위성사진에서 찾아, 이전과 이후 사진으로 비교 |
| 건물과 시세 | 건물 정보, 반경 500m의 최근 2년 매매 실거래 추이 |
| 범죄 발생 밀도 | 최근 1년 범죄 발생 밀도 등급(1~10) |
| 리포트 | 기본 리포트, 직접 물어보는 질문 리포트 |
| 내 건물 | 폴더로 묶기, 메모, 색과 이름표를 지도에 표시 |

PC와 휴대폰 화면을 모두 지원한다.

**만드는 중**: 전세, 예산, 아이 학교처럼 사는 사람의 질문에 더 잘 답하는 방식을 시험하고 있다. 전세가율과 월세
같은 재료는 계산해 두었고, 아직 화면에는 연결하지 않았다.

## 구조

```mermaid
flowchart LR
    FE["React + OpenLayers"]

    subgraph Server["Docker Compose"]
        API["API<br/>Django + DRF"]
        IO["worker-io<br/>위성·실거래·범죄 수집"]
        CPU["worker-cpu<br/>계절 합성·변화 분석"]
        GPU["worker-gpu<br/>리포트 생성"]
        REDIS[("Redis<br/>큐·캐시·잠금")]
        DB[("PostgreSQL<br/>+ PostGIS")]
        COG[("위성 결과 파일<br/>COG")]
        TILER["TiTiler"]
    end

    EXT[["CDSE · 공공데이터포털<br/>생활안전지도"]]
    LLM["Ollama<br/>gpt-oss:20b"]

    FE -->|조회·로그인·리포트| API
    FE -->|위성 타일| TILER
    API --> DB
    API -->|반경만 읽기| COG
    API -->|생성 요청| REDIS
    REDIS --> GPU
    GPU --> LLM
    GPU --> DB
    EXT --> IO
    IO --> DB
    IO -->|내려받은 장면| CPU
    CPU --> COG
    CPU --> DB
    TILER --> COG
```

| 부분 | 기술 |
| --- | --- |
| 화면 | React 19, TypeScript, Vite, Tailwind CSS, OpenLayers, TanStack Query, Zustand, Chart.js |
| 서버 | Python 3.11, Django 5, DRF, Celery, Redis, PostgreSQL 16 + PostGIS |
| 위성 | Sentinel-2, rasterio, NumPy, GeoPandas, TiTiler |
| 글쓰기 | gpt-oss:20b(로컬 Ollama) |

글쓰기 모델은 지금 시범으로 `gpt-oss:20b`를 쓴다. 앞으로 120b 같은 더 큰 모델로 올릴 계획이다.

## 이렇게 만든 이유

### 건물마다 미리 계산하지 않는다

위성 분석은 지역 전체를 계절마다 한 번만 하고, 결과를 날짜와 범위와 함께 목록(`raster_product`)에 쌓는다. 건물을
누르면 그 자리에서 반경만큼만 읽어 계산한다. 17만 동의 결과를 저장할 필요가 없고, 분석 방법을 바꿔도 목록만 다시
쌓으면 된다.

### 좌표계를 섞지 않는다

건물 같은 도형은 EPSG:4326으로 저장하고, 미터 계산은 `::geography`로 한다. 위성 파일은 다시 투영하면 화소 값이
달라지므로 원래 좌표계(EPSG:32652)를 지키고, 대신 반경 도형을 그 좌표계로 바꿔서 읽는다.

### 나무를 개발로 잘못 보지 않게 여름끼리만 비교한다

계절이 다르면 잎이 나고 지는 것이 땅이 바뀐 것처럼 잡힌다. 그래서 가장 최근 여름을 1, 2, 3년 전 여름과 비교하고,
밝기와 흙빛, 식물 지수로 바뀐 땅을 찾는다. 3,000㎡보다 작은 변화는 찾지 못하고, 무엇이 들어서는지는 알 수 없다.

### 숫자는 코드가, 글은 모델이 맡는다

모델이 숫자를 지어내지 못하게 본문에 숫자를 직접 쓰지 못하게 했다. 모델은 `{{green.ratio_pct}}` 같은 자리만 적고,
실제 값은 코드가 채운다. 높다, 줄었다 같은 비교 문장도 코드가 만든다. 저장하기 전에 형식, 없는 값, 금지한 말(사고팔라는
권유, 가격 예측, '안전'과 '위험')을 검사한다. 걸리면 이유를 붙여 두 번까지 다시 쓰게 하고, 그래도 안 되면 실패로 처리한다.

### 모르는 것은 모른다고 한다

"걸리는 점이 없다"를 "괜찮다"로 말하지 않는다. 집주인의 빚처럼 우리가 볼 수 없는 것은 어디서 확인하는지 알려 준다.
가격을 예측하거나 사고팔라고 권하지 않는다.

## 실행 방법

Docker, Node.js 26, [Ollama](https://ollama.com)가 필요하다.

```bash
cp .env.example .env      # 값 채우기
ollama pull gpt-oss:20b

docker compose up -d db redis
docker compose run --rm api python manage.py migrate
docker compose up -d

cd frontend
npm install
npm run dev               # http://localhost:5173
```

API 문서는 http://localhost:8000/api/docs/ 에서 볼 수 있다. 처음에는 데이터가 비어 있다. 건물, 위성, 실거래를 채우는
방법은 [설치와 운영](docs/setup.md)에 있다.

## 문서

| 문서 | 내용 |
| --- | --- |
| [기획서](docs/plan.md) | 무엇을 왜 만드는지, 만드는 순서 |
| [기술 명세](docs/spec.md) | 데이터, 위성 처리, API, 리포트 규칙 |
| [설치와 운영](docs/setup.md) | 데이터 적재, 지역 추가, 정기 작업 |
| [데이터 출처](docs/data_sources.md) | 제공처와 이용 조건 |
| [특이사항](docs/notes.md) | 고장처럼 보이지만 아닌 것, 공개 전에 바꿀 것 |

## 데이터 출처

| 데이터 | 출처 |
| --- | --- |
| 위성사진 | Copernicus Sentinel-2 L2A(CDSE). Contains modified Copernicus Sentinel data 2023–2026 |
| 건물, 행정경계 | 국토교통부 브이월드 GIS건물통합정보, 법정구역정보 |
| 실거래가 | 국토교통부 실거래가 공개시스템(공공데이터포털) |
| 범죄 발생 밀도 | 경찰청 생활안전지도. 등급이 높다고 현재 위험하다는 뜻은 아니다 |
| 학교, 통학구역 | 한국교육시설안전원 |
| 배경지도 | © OpenStreetMap contributors |

지관이 보여 주는 내용은 참고 정보이며 투자 자문이 아니다. 데이터를 쓸 때는 각 출처의 이용 조건을 따라야 한다.
