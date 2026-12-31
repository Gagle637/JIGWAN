"""0009가 기존(v1) change_area 행을 지우지 않고 geom만 MultiPolygon으로 바꾸는지, 되돌리면
다시 Polygon으로(ST_GeometryN(1), 첫 조각만) 돌아가는지 실제로 migrate해서 확인한다
("자동 변환"을 가정하지 않는다).

TransactionTestCase를 쓴다 — 마이그레이션 실행 자체가 DDL이라 일반 TestCase의 트랜잭션
롤백 안에서는 재현되지 않는다. tearDown에서 반드시 최신 마이그레이션 상태로 돌려놓는다
(안 그러면 이 테스트 뒤에 도는 다른 테스트가 깨진다)."""
from django.apps import apps as global_apps
from django.contrib.gis.geos import Polygon
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

_BEFORE = [("satellite", "0008_rasterproduct_composited_at")]
_AFTER = [("satellite", "0009_change_area_v2_and_baseline")]


class ChangeAreaV2MigrationTest(TransactionTestCase):
    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_forward_wraps_polygon_and_reverse_unwraps_first_piece(self):
        executor = MigrationExecutor(connection)
        executor.migrate(_BEFORE)

        old_apps = executor.loader.project_state(_BEFORE).apps
        OldRasterProduct = old_apps.get_model("satellite", "RasterProduct")
        OldChangeArea = old_apps.get_model("satellite", "ChangeArea")

        bbox = Polygon.from_bbox((127.0, 36.0, 127.1, 36.1))
        bbox.srid = 4326
        product = OldRasterProduct.objects.create(
            region_code="30",
            product_type="change_mask",
            year=2026,
            season="summer",
            period_start="2026-06-01",
            period_end="2026-08-31",
            compare_period="1y",
            bbox=bbox,
            cog_path="/tmp/x_change_mask_1y.tif",
            algo_version="green_v1",
            scene_ids=[],
            valid_ratio=1.0,
            is_published=True,
        )
        old_geom = Polygon.from_bbox((127.01, 36.01, 127.02, 36.02))
        old_geom.srid = 4326
        change_area = OldChangeArea.objects.create(
            product=product, period="1y", area_m2=1234.0, delta_ndbi=0.2, delta_ndvi=-0.3,
            geom=old_geom,
        )
        change_area_id = change_area.id

        # 0009로 올린다.
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(_AFTER)

        NewChangeArea = global_apps.get_model("satellite", "ChangeArea")
        row = NewChangeArea.objects.get(pk=change_area_id)

        assert row.geom.geom_type == "MultiPolygon"
        assert row.geom.num_geom == 1
        assert row.geom[0].equals(old_geom)
        assert row.kind is None
        assert row.delta_brightness is None
        assert row.soil_tone_median is None
        assert row.delta_ndbi == 0.2  # v1 값 그대로 보존
        assert row.delta_ndvi == -0.3
        assert row.area_m2 == 1234.0

        # 되돌린다 — v1 시절처럼 조각 하나뿐인 MultiPolygon은 손실 없이 Polygon으로 돌아가야 한다.
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(_BEFORE)

        reverted_apps = executor.loader.project_state(_BEFORE).apps
        RevertedChangeArea = reverted_apps.get_model("satellite", "ChangeArea")
        reverted_row = RevertedChangeArea.objects.get(pk=change_area_id)
        assert reverted_row.geom.geom_type == "Polygon"
        assert reverted_row.geom.equals(old_geom)
        assert reverted_row.delta_ndbi == 0.2

    def test_reverse_with_v2_rows_deletes_v2_rows_and_keeps_v1(self):
        """delta_ndbi가 비어 있는 v2 행이 있으면 되돌리기(0009->0008)가 NOT NULL 제약에서
        실패했다 — v2 행만 지우고 v1 행은 그대로 두는지 확인한다(실제로 재현해서 고침)."""
        from django.contrib.gis.geos import MultiPolygon

        executor = MigrationExecutor(connection)
        executor.migrate(_AFTER)

        RasterProductModel = global_apps.get_model("satellite", "RasterProduct")
        ChangeAreaModel = global_apps.get_model("satellite", "ChangeArea")

        bbox = Polygon.from_bbox((127.0, 36.0, 127.1, 36.1))
        bbox.srid = 4326

        v1_product = RasterProductModel.objects.create(
            region_code="30", product_type="change_mask", year=2026, season="summer",
            period_start="2026-06-01", period_end="2026-08-31", compare_period="1y",
            bbox=bbox, cog_path="/tmp/x_change_mask_1y.tif", algo_version="green_v1",
            scene_ids=[], valid_ratio=1.0, is_published=True,
        )
        v1_geom = MultiPolygon(Polygon.from_bbox((127.01, 36.01, 127.02, 36.02)))
        v1_geom.srid = 4326
        v1_row = ChangeAreaModel.objects.create(
            product=v1_product, period="1y", area_m2=100.0, delta_ndbi=0.2, delta_ndvi=-0.3,
            geom=v1_geom,
        )

        v2_product = RasterProductModel.objects.create(
            region_code="30", product_type="change_mask", year=2026, season="summer",
            period_start="2026-06-01", period_end="2026-08-31", compare_period=None,
            bbox=bbox, cog_path="/tmp/x_change_mask_v2.tif", algo_version="change_v2",
            scene_ids=[], valid_ratio=1.0, is_published=False,
        )
        v2_geom = MultiPolygon(Polygon.from_bbox((127.03, 36.03, 127.04, 36.04)))
        v2_geom.srid = 4326
        v2_row = ChangeAreaModel.objects.create(
            product=v2_product, period="1y", area_m2=200.0, delta_ndvi=-0.1,
            kind=ChangeAreaModel.Kind.CLEARED, delta_brightness=0.1, soil_tone_median=0.1,
            geom=v2_geom,
        )
        v1_id, v2_id = v1_row.id, v2_row.id

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(_BEFORE)  # NOT NULL 위반으로 터지면 안 된다

        reverted_apps = executor.loader.project_state(_BEFORE).apps
        RevertedChangeArea = reverted_apps.get_model("satellite", "ChangeArea")
        assert RevertedChangeArea.objects.filter(pk=v1_id).exists()
        assert not RevertedChangeArea.objects.filter(pk=v2_id).exists()
        assert RevertedChangeArea.objects.get(pk=v1_id).delta_ndbi == 0.2
