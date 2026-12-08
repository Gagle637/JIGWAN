# 지관 프론트엔드

Vite + React + TypeScript + Tailwind CSS.

## 실행

```bash
npm install
npm run dev
```

백엔드(`backend/`)가 `http://localhost:8000`, TiTiler가 `http://localhost:8001`에서 떠 있어야
한다. dev 서버(`vite.config.ts`의 proxy)가 `/api`·`/titiler` 요청을 그쪽으로 넘긴다.

## 환경 변수

`.env.example` 참고.

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `VITE_API_BASE` | (비워 둠, `/api` 프록시 사용) | 프록시 없이 다른 백엔드 주소를 쓸 때의 덮어쓰기용 |

## 좌표계

- API 입출력: EPSG:4326
- 지도 표출: EPSG:3857
