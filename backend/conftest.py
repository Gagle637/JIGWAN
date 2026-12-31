import pytest


@pytest.fixture(autouse=True)
def _isolate_satellite_cog_dirs(tmp_path, settings):
    """satellite.composite/ingest가 실제로 파일을 쓰는 결과 COG 저장 위치를 테스트마다
    새 임시 폴더로 돌려(운영 폴더에 가짜 COG가 쌓이지 않게)."""
    settings.SATELLITE_SCENE_COG_DIR = str(tmp_path / "satellite_scenes")
    settings.RESULT_COG_DIR = str(tmp_path / "cog")
