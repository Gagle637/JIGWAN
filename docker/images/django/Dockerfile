FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# GDAL/GEOS/PROJ: django.contrib.gis + rasterio/geopandas/shapely 빌드·런타임 의존성
RUN apt-get update && apt-get install -y --no-install-recommends \
    gdal-bin \
    libgdal-dev \
    libgeos-dev \
    libproj-dev \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 빌드 시점에 GDAL이 실제로 깔렸는지 바로 확인(링크가 깨지면 여기서 빌드가 실패한다)
RUN gdalinfo --version

WORKDIR /app/backend

COPY backend/requirements/base.txt requirements/base.txt
COPY backend/requirements/dev.txt requirements/dev.txt
COPY backend/requirements/constraints.txt requirements/constraints.txt
RUN pip install --no-cache-dir -r requirements/dev.txt -c requirements/constraints.txt

# django.contrib.gis가 ctypes로 같은 GDAL을 찾는지도 확인(settings 없이 최소 구성으로)
RUN python -c "import django; from django.conf import settings; settings.configure(); \
from django.contrib.gis.gdal import gdal_version; print('GeoDjango sees GDAL', gdal_version())"

COPY backend/ /app/backend/

EXPOSE 8000

# compose의 api 서비스는 command:로 이 값을 덮어쓰지만, compose 없이 이미지를 직접
# 띄울 때도 같은 기본값(워커 2개, 스레드 4개)을 쓰게 맞춘다.
ENV API_WORKERS=2 \
    API_THREADS=4

# exec가 없으면 sh가 종료 신호를 gunicorn에 넘기지 않아 정상 종료되지 않는다.
CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --worker-class gthread --workers ${API_WORKERS} --threads ${API_THREADS}"]
