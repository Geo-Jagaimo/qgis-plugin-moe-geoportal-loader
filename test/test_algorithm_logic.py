import os
import re
import shutil
import tempfile
import unittest
from html import unescape
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingOutputFile,
    QgsProcessingOutputLayerDefinition,
    QgsProcessingOutputNumber,
    QgsProcessingOutputString,
    QgsProcessingParameterExtent,
    QgsProcessingParameterString,
    QgsProcessingUtils,
    QgsProject,
    QgsRectangle,
    QgsReferencedRectangle,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication, QTranslator
from qgis.PyQt.QtGui import QColor
from qgis.testing import start_app

from data_loader.algorithm import (
    EXTENT_EXAMPLE,
    WHERE_EXAMPLE,
    MOELoaderAlgorithm,
    _StylePostProcessor,
)
from data_loader.settings_datasets import DATASETS
from data_loader.settings_prefecture import PREFECTURES

QM_JA = os.path.join(os.path.dirname(__file__), "..", "i18n", "data_loader_ja.qm")


class TestExtractOutputPath(unittest.TestCase):
    """Tests for MOELoaderAlgorithm._extract_output_path"""

    def setUp(self):
        self.alg = MOELoaderAlgorithm()

    def test_simple_file_path(self):
        result = self.alg._extract_output_path("/tmp/output.gpkg")
        self.assertEqual(result, "/tmp/output.gpkg")

    def test_path_with_pipe_separator(self):
        result = self.alg._extract_output_path("/tmp/output.gpkg|layername=foo")
        self.assertEqual(result, "/tmp/output.gpkg")

    def test_ogr_dbname_with_quotes(self):
        result = self.alg._extract_output_path(
            "ogr:dbname='/tmp/out.gpkg' table='layer'"
        )
        self.assertEqual(result, "/tmp/out.gpkg")

    def test_ogr_dbname_without_quotes(self):
        result = self.alg._extract_output_path("ogr:dbname=/tmp/out.gpkg table='layer'")
        self.assertEqual(result, "/tmp/out.gpkg")

    def test_none_input(self):
        result = self.alg._extract_output_path(None)
        self.assertEqual(result, "")

    def test_empty_string(self):
        result = self.alg._extract_output_path("")
        self.assertEqual(result, "")

    def test_memory_output(self):
        result = self.alg._extract_output_path("memory:")
        self.assertEqual(result, "memory:")

    def test_pipe_at_start(self):
        result = self.alg._extract_output_path("|layername=foo")
        self.assertEqual(result, "")


class TestBuildLayerName(unittest.TestCase):
    """Tests for MOELoaderAlgorithm._build_layer_name"""

    def setUp(self):
        self.alg = MOELoaderAlgorithm()

    def test_no_prefecture(self):
        dataset = {"name": "サンゴ礁調査"}
        result = self.alg._build_layer_name(dataset, False, None)
        self.assertEqual(result, "サンゴ礁調査")

    def test_with_prefecture_hokkaido(self):
        dataset = {"name": "植生図 - 都道府県別"}
        result = self.alg._build_layer_name(dataset, True, 0)
        expected_pref = list(PREFECTURES.values())[0]  # 北海道
        self.assertEqual(result, f"{expected_pref}_植生図")

    def test_with_prefecture_tokyo(self):
        dataset = {"name": "自然度 - 都道府県別"}
        tokyo_idx = list(PREFECTURES.keys()).index("13")
        result = self.alg._build_layer_name(dataset, True, tokyo_idx)
        self.assertEqual(result, "東京都_自然度")

    def test_strip_prefecture_suffix_no_prefecture_flag(self):
        dataset = {"name": "自然度 - 都道府県別"}
        result = self.alg._build_layer_name(dataset, False, None)
        self.assertEqual(result, "自然度")

    def test_name_without_suffix(self):
        dataset = {"name": "全国クマ類分布"}
        result = self.alg._build_layer_name(dataset, False, None)
        self.assertEqual(result, "全国クマ類分布")

    def test_has_prefecture_but_pref_idx_none(self):
        dataset = {"name": "植生図 - 都道府県別"}
        result = self.alg._build_layer_name(dataset, True, None)
        self.assertEqual(result, "植生図")

    def test_last_prefecture_okinawa(self):
        dataset = {"name": "植生図 - 都道府県別"}
        okinawa_idx = list(PREFECTURES.keys()).index("47")
        result = self.alg._build_layer_name(dataset, True, okinawa_idx)
        self.assertEqual(result, "沖縄県_植生図")


class TestCrsFromEsriSpatialRefLogic(unittest.TestCase):
    """Tests for _crs_from_esri_spatial_ref logic (WKID mapping, fallback chain).

    Uses mocks so tests pass regardless of PROJ database availability.
    """

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.feedback = MagicMock()

    def test_none_input(self):
        crs = self.alg._crs_from_esri_spatial_ref(None, self.feedback)
        self.assertIsNone(crs)

    def test_empty_dict(self):
        crs = self.alg._crs_from_esri_spatial_ref({}, self.feedback)
        self.assertIsNone(crs)

    def test_invalid_wkid_string(self):
        crs = self.alg._crs_from_esri_spatial_ref({"wkid": "abc"}, self.feedback)
        self.assertIsNone(crs)
        self.feedback.reportError.assert_called()

    def test_esri_102100_mapped_to_3857(self):
        mock_crs = MagicMock()
        mock_crs.isValid.return_value = True
        mock_crs.authid.return_value = "EPSG:3857"
        with patch(
            "qgis.core.QgsCoordinateReferenceSystem.fromEpsgId",
            return_value=mock_crs,
        ) as mock_from:
            crs = self.alg._crs_from_esri_spatial_ref({"wkid": 102100}, self.feedback)
            mock_from.assert_called_with(3857)
            self.assertIsNotNone(crs)

    def test_esri_102113_mapped_to_3857(self):
        mock_crs = MagicMock()
        mock_crs.isValid.return_value = True
        with patch(
            "qgis.core.QgsCoordinateReferenceSystem.fromEpsgId",
            return_value=mock_crs,
        ) as mock_from:
            self.alg._crs_from_esri_spatial_ref({"wkid": 102113}, self.feedback)
            mock_from.assert_called_with(3857)

    def test_standard_wkid_passed_directly(self):
        mock_crs = MagicMock()
        mock_crs.isValid.return_value = True
        with patch(
            "qgis.core.QgsCoordinateReferenceSystem.fromEpsgId",
            return_value=mock_crs,
        ) as mock_from:
            self.alg._crs_from_esri_spatial_ref({"wkid": 4326}, self.feedback)
            mock_from.assert_called_with(4326)

    def test_latest_wkid_takes_priority_over_wkid(self):
        mock_crs = MagicMock()
        mock_crs.isValid.return_value = True
        with patch(
            "qgis.core.QgsCoordinateReferenceSystem.fromEpsgId",
            return_value=mock_crs,
        ) as mock_from:
            self.alg._crs_from_esri_spatial_ref(
                {"latestWkid": 4326, "wkid": 102100}, self.feedback
            )
            # latestWkid=4326 is used, not wkid=102100 mapped to 3857
            mock_from.assert_called_with(4326)

    def test_wkt_fallback_when_no_wkid(self):
        wkt = (
            'GEOGCS["GCS_WGS_1984",'
            'DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
            'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]'
        )
        mock_crs = MagicMock()
        mock_crs.createFromWkt.return_value = True
        with patch(
            "data_loader.algorithm.QgsCoordinateReferenceSystem",
            return_value=mock_crs,
        ):
            crs = self.alg._crs_from_esri_spatial_ref({"wkt": wkt}, self.feedback)
            mock_crs.createFromWkt.assert_called_once_with(wkt)
            self.assertIsNotNone(crs)

    def test_latest_wkt_used_when_wkt_absent(self):
        wkt = 'GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]'
        mock_crs = MagicMock()
        mock_crs.createFromWkt.return_value = True
        with patch(
            "data_loader.algorithm.QgsCoordinateReferenceSystem",
            return_value=mock_crs,
        ):
            crs = self.alg._crs_from_esri_spatial_ref({"latestWkt": wkt}, self.feedback)
            mock_crs.createFromWkt.assert_called_once_with(wkt)
            self.assertIsNotNone(crs)

    def test_returns_none_when_wkid_invalid_and_no_wkt(self):
        invalid_crs = MagicMock()
        invalid_crs.isValid.return_value = False
        with patch(
            "qgis.core.QgsCoordinateReferenceSystem.fromEpsgId",
            return_value=invalid_crs,
        ):
            crs = self.alg._crs_from_esri_spatial_ref({"wkid": 999999}, self.feedback)
            self.assertIsNone(crs)


class TestCrsFromEsriSpatialRefIntegration(unittest.TestCase):
    """Integration tests using real CRS creation (requires PROJ database)."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        start_app()
        # Not at import time: until QGIS starts, PROJ may not find its database
        # (QGIS.app on macOS), and QGIS then keeps EPSG:4326 invalid for the run
        if not QgsCoordinateReferenceSystem.fromEpsgId(4326).isValid():
            raise unittest.SkipTest("PROJ database not available")

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.feedback = MagicMock()

    def test_real_crs_4326(self):
        crs = self.alg._crs_from_esri_spatial_ref({"wkid": 4326}, self.feedback)
        self.assertIsNotNone(crs)
        self.assertTrue(crs.isValid())  # type: ignore
        self.assertEqual(crs.authid(), "EPSG:4326")  # type: ignore

    def test_real_crs_102100_to_3857(self):
        crs = self.alg._crs_from_esri_spatial_ref({"wkid": 102100}, self.feedback)
        self.assertIsNotNone(crs)
        self.assertEqual(crs.authid(), "EPSG:3857")  # type: ignore

    def test_real_crs_jgd2011(self):
        crs = self.alg._crs_from_esri_spatial_ref({"wkid": 6690}, self.feedback)
        self.assertIsNotNone(crs)
        self.assertTrue(crs.isValid())  # type: ignore


class TestFetchJson(unittest.TestCase):
    """Tests for MOELoaderAlgorithm._fetch_json"""

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.feedback = MagicMock()

    @patch("data_loader.algorithm.get_json")
    def test_valid_json_response(self, mock_get_json):
        expected = {"layers": [{"id": 0}]}
        mock_get_json.return_value = expected

        url = "https://example.com/api?f=json"
        result = self.alg._fetch_json(url, self.feedback, "test")
        self.assertEqual(result, expected)
        # The feedback is passed on so that canceling aborts the request
        mock_get_json.assert_called_once_with(url, self.feedback)

    @patch("data_loader.algorithm.get_json")
    def test_rejects_non_http_schemes(self, mock_get_json):
        for url in ("ftp://example.com/data", "file:///etc/passwd", "javascript:x"):
            with self.subTest(url=url), self.assertRaises(QgsProcessingException):
                self.alg._fetch_json(url, self.feedback, "test")
        mock_get_json.assert_not_called()

    @patch("data_loader.algorithm.get_json")
    def test_network_error(self, mock_get_json):
        mock_get_json.side_effect = OSError("Connection refused")
        with self.assertRaises(QgsProcessingException) as raised:
            self.alg._fetch_json("https://example.com/api", self.feedback, "test error")
        self.assertIn("test error: Connection refused", str(raised.exception))

    @patch("data_loader.algorithm.get_json")
    def test_invalid_json_response(self, mock_get_json):
        mock_get_json.side_effect = ValueError("Expecting value")
        with self.assertRaises(QgsProcessingException):
            self.alg._fetch_json("https://example.com/api", self.feedback, "parse")

    @patch("data_loader.algorithm.get_json")
    def test_accepts_http_scheme(self, mock_get_json):
        mock_get_json.return_value = {"ok": True}
        result = self.alg._fetch_json("http://example.com/api", self.feedback, "test")
        self.assertEqual(result, {"ok": True})

    @patch("data_loader.algorithm.get_json")
    def test_arcgis_error_response_raises(self, mock_get_json):
        body = {"error": {"code": 499, "message": "Token Required"}}
        mock_get_json.return_value = body

        with self.assertRaises(QgsProcessingException) as raised:
            self.alg._fetch_json(
                "https://example.com/api", self.feedback, "error context"
            )
        self.assertIn("error context: 499 Token Required", str(raised.exception))


class TestResolveLayerUrlAndMeta(unittest.TestCase):
    """Tests for MOELoaderAlgorithm._resolve_layer_url_and_meta"""

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.feedback = MagicMock()

    def test_success_returns_tuple(self):
        service_meta = {"layers": [{"id": 0}], "spatialReference": {}}
        layer_meta = {"extent": {}, "spatialReference": {}}

        with patch.object(
            self.alg, "_fetch_json", side_effect=[service_meta, layer_meta]
        ):
            result = self.alg._resolve_layer_url_and_meta(
                "https://example.com/FeatureServer", self.feedback
            )
            self.assertIsNotNone(result)
            layer_url, svc, lyr = result  # type: ignore
            self.assertEqual(layer_url, "https://example.com/FeatureServer/0")
            self.assertEqual(svc, service_meta)
            self.assertEqual(lyr, layer_meta)

    def test_uses_first_layer_id(self):
        service_meta = {"layers": [{"id": 5}, {"id": 10}]}
        layer_meta = {}

        with patch.object(
            self.alg, "_fetch_json", side_effect=[service_meta, layer_meta]
        ):
            result = self.alg._resolve_layer_url_and_meta(
                "https://example.com/FeatureServer", self.feedback
            )
            layer_url, _, _ = result  # type: ignore
            self.assertEqual(layer_url, "https://example.com/FeatureServer/5")

    def test_no_layers_raises(self):
        service_meta = {"layers": []}
        with patch.object(self.alg, "_fetch_json", return_value=service_meta):
            with self.assertRaises(QgsProcessingException):
                self.alg._resolve_layer_url_and_meta(
                    "https://example.com/FeatureServer", self.feedback
                )

    def test_missing_layers_key_raises(self):
        service_meta = {"services": []}
        with patch.object(self.alg, "_fetch_json", return_value=service_meta):
            with self.assertRaises(QgsProcessingException):
                self.alg._resolve_layer_url_and_meta(
                    "https://example.com/FeatureServer", self.feedback
                )

    def test_service_fetch_failure_raises(self):
        error = QgsProcessingException("Failed to fetch FeatureServer metadata")
        with patch.object(self.alg, "_fetch_json", side_effect=error):
            with self.assertRaises(QgsProcessingException):
                self.alg._resolve_layer_url_and_meta(
                    "https://example.com/FeatureServer", self.feedback
                )

    def test_layer_meta_fetch_failure_returns_empty_dict(self):
        service_meta = {"layers": [{"id": 0}]}
        error = QgsProcessingException("Failed to fetch layer metadata")
        with patch.object(self.alg, "_fetch_json", side_effect=[service_meta, error]):
            result = self.alg._resolve_layer_url_and_meta(
                "https://example.com/FeatureServer", self.feedback
            )
            _, _, lyr = result
            self.assertEqual(lyr, {})
            self.feedback.pushWarning.assert_called_once()


ANAGUMA = list(DATASETS).index("anaguma")
VG_50000 = list(DATASETS).index("vg_50000")


class _InitializedAlgorithmTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        start_app()

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.alg.initAlgorithm()
        self.context = QgsProcessingContext()


class TestCheckParameterValues(_InitializedAlgorithmTestCase):
    """Invalid selections must stop the algorithm before it runs, with the
    reason, which callers such as Mapsuke then get."""

    def _check(self, **parameters):
        parameters = {"OUTPUT": "TEMPORARY_OUTPUT", **parameters}
        return self.alg.checkParameterValues(parameters, self.context)

    def test_prefecture_required_but_missing(self):
        for value in (None, ""):
            with self.subTest(value=value):
                ok, message = self._check(CATEGORY=VG_50000, PREFECTURE=value)
                self.assertFalse(ok)
                self.assertEqual(message, self.alg.tr("Please select a prefecture."))

    def test_prefecture_required_and_provided(self):
        for parameters in ({"PREFECTURE": 0}, {"PREFECTURE_CODE": "13"}):
            with self.subTest(parameters=parameters):
                ok, message = self._check(CATEGORY=VG_50000, **parameters)
                self.assertTrue(ok, message)

    def test_no_prefecture_required(self):
        ok, message = self._check(CATEGORY=ANAGUMA, PREFECTURE=None)
        self.assertTrue(ok, message)

    def test_arcgis_layer_needs_no_output(self):
        parameters = {"CATEGORY": ANAGUMA, "ADD_AS_ARCGIS_LAYER": True}
        ok, message = self.alg.checkParameterValues(parameters, self.context)
        self.assertTrue(ok, message)

    def test_saving_needs_an_output(self):
        expected = self.alg.tr("Please specify the save location for the output layer.")
        for output in ({}, {"OUTPUT": None}, {"OUTPUT": ""}):
            for mode in ({}, {"ADD_AS_ARCGIS_LAYER": False}):
                parameters = {"CATEGORY": ANAGUMA, **output, **mode}
                with self.subTest(parameters=parameters):
                    ok, message = self.alg.checkParameterValues(
                        parameters, self.context
                    )
                    self.assertFalse(ok)
                    self.assertEqual(message, expected)

    def test_output_is_optional_but_created_by_default(self):
        definition = self.alg.parameterDefinition("OUTPUT")
        self.assertTrue(definition.flags() & Qgis.ProcessingParameterFlag.Optional)
        self.assertTrue(definition.createByDefault())

    def test_unknown_dataset_id_lists_the_ids(self):
        ok, message = self._check(DATASET="no_such_dataset")
        self.assertFalse(ok)
        self.assertIn("no_such_dataset", message)
        for key in DATASETS:
            self.assertIn(key, message)

    def test_unknown_prefecture_code_lists_the_codes(self):
        ok, message = self._check(DATASET="vg_50000", PREFECTURE_CODE="48")
        self.assertFalse(ok)
        self.assertIn("48", message)
        for code, name in PREFECTURES.items():
            self.assertIn(f"{code} ({name})", message)


class TestSelection(_InitializedAlgorithmTestCase):
    """DATASET and PREFECTURE_CODE select by ID and JIS code and take
    precedence over CATEGORY and PREFECTURE, which take positions."""

    def _select(self, **parameters):
        return self.alg._selection(parameters, self.context)

    def test_positions_work_as_before(self):
        self.assertEqual(self._select(CATEGORY=ANAGUMA), ("anaguma", None))
        # Positions start at 0: 12 is Tokyo and 13 Kanagawa
        self.assertEqual(
            self._select(CATEGORY=VG_50000, PREFECTURE=12), ("vg_50000", "13")
        )
        self.assertEqual(
            self._select(CATEGORY=VG_50000, PREFECTURE=13), ("vg_50000", "14")
        )

    def test_id_and_code_take_precedence(self):
        self.assertEqual(
            self._select(CATEGORY=VG_50000, DATASET="anaguma"), ("anaguma", None)
        )
        self.assertEqual(
            self._select(
                CATEGORY=ANAGUMA, DATASET="vg_50000", PREFECTURE=0, PREFECTURE_CODE="13"
            ),
            ("vg_50000", "13"),
        )

    def test_empty_values_fall_back_to_positions(self):
        for empty in (None, ""):
            with self.subTest(empty=empty):
                self.assertEqual(
                    self._select(
                        CATEGORY=VG_50000,
                        DATASET=empty,
                        PREFECTURE=12,
                        PREFECTURE_CODE=empty,
                    ),
                    ("vg_50000", "13"),
                )

    def test_leading_zero_may_be_omitted(self):
        for value in ("1", 1, " 01 "):
            with self.subTest(value=value):
                self.assertEqual(
                    self._select(DATASET="vg_50000", PREFECTURE_CODE=value),
                    ("vg_50000", "01"),
                )

    def test_prefecture_is_ignored_for_national_datasets(self):
        self.assertEqual(
            self._select(DATASET="anaguma", PREFECTURE=12, PREFECTURE_CODE="99"),
            ("anaguma", None),
        )

    def test_invalid_values(self):
        for parameters in (
            {"DATASET": "Anaguma"},
            {"DATASET": "vg_50000", "PREFECTURE_CODE": "00"},
            {"DATASET": "vg_50000", "PREFECTURE_CODE": "48"},
            {"DATASET": "vg_50000", "PREFECTURE_CODE": "131"},
            {"DATASET": "vg_50000", "PREFECTURE_CODE": "-1"},
            {"DATASET": "vg_50000", "PREFECTURE_CODE": "tokyo"},
        ):
            with self.subTest(parameters=parameters):
                with self.assertRaises(QgsProcessingException):
                    self._select(**parameters)

    def test_new_parameters_are_advanced(self):
        names = [definition.name() for definition in self.alg.parameterDefinitions()]
        self.assertEqual(names[names.index("CATEGORY") + 1], "DATASET")
        self.assertEqual(names[names.index("PREFECTURE") + 1], "PREFECTURE_CODE")
        for name in ("DATASET", "PREFECTURE_CODE"):
            with self.subTest(parameter=name):
                flags = self.alg.parameterDefinition(name).flags()
                self.assertTrue(flags & Qgis.ProcessingParameterFlag.Advanced)
                self.assertTrue(flags & Qgis.ProcessingParameterFlag.Optional)
        for name in ("CATEGORY", "PREFECTURE"):
            with self.subTest(parameter=name):
                flags = self.alg.parameterDefinition(name).flags()
                self.assertFalse(flags & Qgis.ProcessingParameterFlag.Advanced)

    def test_help_of_the_dataset_id_lists_every_dataset(self):
        help_text = self.alg.parameterDefinition("DATASET").help()
        for key, dataset in DATASETS.items():
            self.assertIn(f"{key} ({dataset['name']})", help_text)


class TestParameterHelp(_InitializedAlgorithmTestCase):
    """The help of each parameter, which the dialog shows as its tooltip and
    processing.algorithmHelp() prints for code and AI agents."""

    def _help(self, name):
        return self.alg.parameterDefinition(name).help()

    def test_every_parameter_has_help(self):
        for definition in self.alg.parameterDefinitions():
            with self.subTest(parameter=definition.name()):
                self.assertTrue(definition.help())

    def test_every_help_is_translated(self):
        english = {d.name(): d.help() for d in self.alg.parameterDefinitions()}
        _install_japanese(self)
        alg = MOELoaderAlgorithm()
        alg.initAlgorithm()
        for definition in alg.parameterDefinitions():
            with self.subTest(parameter=definition.name()):
                self.assertNotEqual(definition.help(), english[definition.name()])

    def test_prefecture_help_names_the_datasets_published_per_prefecture(self):
        help_text = self._help("PREFECTURE")
        for key, dataset in DATASETS.items():
            with self.subTest(dataset=key):
                if dataset["has_prefecture"]:
                    self.assertIn(f"{key} ({dataset['name']})", help_text)
                else:
                    self.assertNotIn(key, help_text)

    def test_extent_example_is_read_as_described(self):
        self.assertIn(EXTENT_EXAMPLE, self._help("EXTENT"))
        parameters = {"EXTENT": EXTENT_EXAMPLE}

        # xmin,xmax,ymin,ymax
        self.assertEqual(
            self.alg.parameterAsExtent(parameters, "EXTENT", self.context),
            QgsRectangle(139.6, 35.6, 139.8, 35.8),
        )
        self.assertEqual(
            self.alg.parameterAsExtentCrs(parameters, "EXTENT", self.context).authid(),
            "EPSG:4326",
        )

    def test_extent_without_crs_is_in_the_crs_of_the_project(self):
        project = QgsProject()
        project.setCrs(QgsCoordinateReferenceSystem("EPSG:6677"))
        self.context.setProject(project)
        parameters = {"EXTENT": EXTENT_EXAMPLE.split(" [")[0]}

        self.assertEqual(
            self.alg.parameterAsExtentCrs(parameters, "EXTENT", self.context).authid(),
            "EPSG:6677",
        )


class TestExtentParameter(unittest.TestCase):
    """The optional extent to load, which the service ignores when it has no area."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        start_app()

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.alg.initAlgorithm()
        self.context = QgsProcessingContext()

    def _check(self, extent):
        parameters = {
            "CATEGORY": list(DATASETS).index("anaguma"),
            "EXTENT": extent,
            "OUTPUT": "TEMPORARY_OUTPUT",
        }
        return self.alg.checkParameterValues(parameters, self.context)

    def test_optional_extent_comes_before_the_filter_and_the_output_crs(self):
        names = [definition.name() for definition in self.alg.parameterDefinitions()]
        self.assertLess(names.index("PREFECTURE"), names.index("EXTENT"))
        start = names.index("EXTENT")
        self.assertEqual(names[start : start + 3], ["EXTENT", "WHERE", "CRS"])

        definition = self.alg.parameterDefinition("EXTENT")
        self.assertIsInstance(definition, QgsProcessingParameterExtent)
        self.assertTrue(definition.flags() & Qgis.ProcessingParameterFlag.Optional)

    def test_rejects_an_extent_without_area(self):
        for extent in (
            "139.7,139.7,35.6,35.7 [EPSG:4326]",
            "139.6,139.7,35.7,35.7 [EPSG:4326]",
            QgsReferencedRectangle(
                QgsRectangle(1, 2, 1, 4), QgsCoordinateReferenceSystem("EPSG:3857")
            ),
        ):
            with self.subTest(extent=extent):
                ok, message = self._check(extent)
                self.assertFalse(ok)
                self.assertTrue(message)

    def test_accepts_an_extent_with_area(self):
        ok, message = self._check("139.6,139.7,35.6,35.7 [EPSG:4326]")
        self.assertTrue(ok, message)

    def test_accepts_no_extent(self):
        for extent in (None, ""):
            with self.subTest(extent=extent):
                ok, message = self._check(extent)
                self.assertTrue(ok, message)


class TestWhereParameter(_InitializedAlgorithmTestCase):
    """The optional WHERE clause, a filter of the dialog and not an advanced
    parameter."""

    def test_is_an_optional_string(self):
        definition = self.alg.parameterDefinition("WHERE")
        self.assertIsInstance(definition, QgsProcessingParameterString)
        self.assertTrue(definition.flags() & Qgis.ProcessingParameterFlag.Optional)
        self.assertFalse(definition.flags() & Qgis.ProcessingParameterFlag.Advanced)

    def test_help_gives_an_example(self):
        self.assertIn(WHERE_EXAMPLE, self.alg.parameterDefinition("WHERE").help())

    def test_blank_clause_loads_everything(self):
        for value in (None, "", "  "):
            with self.subTest(value=value):
                self.assertIsNone(
                    self.alg._where({"WHERE": value}, self.context), value
                )
        self.assertIsNone(self.alg._where({}, self.context))

    def test_surrounding_spaces_are_removed(self):
        where = self.alg._where({"WHERE": f"  {WHERE_EXAMPLE} "}, self.context)
        self.assertEqual(where, WHERE_EXAMPLE)


class TestCheckWhere(unittest.TestCase):
    """The service checks the clause before the layer is opened."""

    LAYER_URL = "https://example.com/FeatureServer/0"

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.feedback = MagicMock()

    @patch("data_loader.algorithm.get_json")
    def test_counts_the_matching_features(self, mock_get_json):
        mock_get_json.return_value = {"count": 1442}
        self.alg._check_where(
            self.LAYER_URL, "com_02 = 'コナラ－クリ群集'", self.feedback
        )

        url = mock_get_json.call_args.args[0]
        parts = urlsplit(url)
        self.assertEqual(parts.path, "/FeatureServer/0/query")
        self.assertEqual(
            parse_qs(parts.query),
            {
                "where": ["com_02 = 'コナラ－クリ群集'"],
                "returnCountOnly": ["true"],
                "f": ["json"],
            },
        )
        self.assertIn("1442", self.feedback.pushInfo.call_args.args[0])

    @patch("data_loader.algorithm.get_json")
    def test_mistake_fails_with_the_reason_of_the_service(self, mock_get_json):
        # As the service answers a field that does not exist
        message = "フィールド名 'nofield' は存在しません。"
        mock_get_json.return_value = {"error": {"code": 500, "message": message}}

        with self.assertRaises(QgsProcessingException) as raised:
            self.alg._check_where(self.LAYER_URL, "nofield = 1", self.feedback)
        self.assertIn("nofield = 1", str(raised.exception))
        self.assertIn(message, str(raised.exception))

    @patch("data_loader.algorithm.get_json")
    def test_no_clause_needs_no_request(self, mock_get_json):
        self.alg._check_where(self.LAYER_URL, None, self.feedback)
        mock_get_json.assert_not_called()


class TestAlgorithmIdentity(unittest.TestCase):
    """Tests for algorithm identity methods"""

    def setUp(self):
        self.alg = MOELoaderAlgorithm()

    def test_name(self):
        self.assertEqual(self.alg.name(), "moe_geoportal_loader")

    def test_display_name(self):
        self.assertIsInstance(self.alg.displayName(), str)
        self.assertGreater(len(self.alg.displayName()), 0)

    def test_group_is_none(self):
        self.assertIsNone(self.alg.group())

    def test_group_id_is_none(self):
        self.assertIsNone(self.alg.groupId())

    def test_create_instance(self):
        instance = self.alg.createInstance()
        self.assertIsInstance(instance, MOELoaderAlgorithm)
        self.assertIsNot(instance, self.alg)

    def test_short_help_string(self):
        help_str = self.alg.shortHelpString()
        self.assertIsInstance(help_str, str)
        self.assertIn("geoportal", help_str.lower())


def _install_japanese(test_case):
    """Translates the plugin into Japanese until the end of the test."""
    translator = QTranslator()
    test_case.assertTrue(translator.load(QM_JA))
    QCoreApplication.installTranslator(translator)
    test_case.addCleanup(QCoreApplication.removeTranslator, translator)


def _tool_list_text(text):
    """The text as Mapsuke's tool list shows it: without tags and entities,
    and with each run of whitespace as one space."""
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", text)).split())


class TestToolListEntry(unittest.TestCase):
    """Tool lists such as Mapsuke's show the display name and only the first
    48 characters of the help: both must tell the kinds of data."""

    HELP_LENGTH = 48

    @classmethod
    def setUpClass(cls):
        start_app()

    def setUp(self):
        self.alg = MOELoaderAlgorithm()

    def _assert_kinds(self, kinds):
        name = _tool_list_text(self.alg.displayName())
        help_text = _tool_list_text(self.alg.shortHelpString())[: self.HELP_LENGTH]
        for kind in kinds["name"]:
            with self.subTest(name=name, kind=kind):
                self.assertIn(kind, name.lower())
        for kind in kinds["help"]:
            with self.subTest(help=help_text, kind=kind):
                self.assertIn(kind, help_text.lower())

    def test_english(self):
        self.assertIn("MOE GeoPortal", self.alg.displayName())
        self._assert_kinds(
            {
                "name": ["vegetation", "mammals", "corals", "seagrass"],
                "help": ["vegetation", "mammal", "bear", "coral", "seagrass"],
            }
        )

    def test_japanese(self):
        _install_japanese(self)
        self.assertIn("環境ジオポータル", self.alg.displayName())
        self._assert_kinds(
            {
                "name": ["植生図", "哺乳類", "サンゴ", "藻場"],
                "help": ["植生図", "哺乳類", "クマ", "サンゴ", "藻場"],
            }
        )

    def test_every_paragraph_is_translated(self):
        english = self.alg.shortHelpString().split("\n")
        _install_japanese(self)
        japanese = self.alg.shortHelpString().split("\n")
        self.assertEqual(len(japanese), len(english))
        for source, translation in zip(english, japanese):
            with self.subTest(paragraph=source):
                self.assertNotEqual(translation, source)


class TestGetBundledQml(unittest.TestCase):
    """Tests for MOELoaderAlgorithm._get_bundled_qml"""

    def setUp(self):
        self.alg = MOELoaderAlgorithm()

    def test_returns_none_for_nonexistent_key(self):
        result = self.alg._get_bundled_qml("nonexistent_dataset_key_xyz")
        self.assertIsNone(result)

    def test_vegetation_maps_use_the_official_styles(self):
        expected = {"vg_50000": "veg50000style.qml"}
        expected.update({f"veg2024bk{i}": "veg2024style.qml" for i in range(1, 9)})
        for key, style in expected.items():
            with self.subTest(dataset=key):
                result = self.alg._get_bundled_qml(key)
                self.assertEqual(os.path.basename(result), style)
                self.assertTrue(os.path.exists(result))

    def test_returns_none_for_dataset_without_style(self):
        self.assertIsNone(self.alg._get_bundled_qml("so4"))

    def test_returns_none_for_none_key(self):
        result = self.alg._get_bundled_qml(None)
        self.assertIsNone(result)


class TestSaveStyleQml(unittest.TestCase):
    """_save_style_qml must notice when QGIS could not write the style."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        start_app()

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.layer = QgsVectorLayer("Point?crs=EPSG:4326", "layer", "memory")
        self.feedback = MagicMock()

    def test_saves_style_next_to_file_output(self):
        out_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, out_dir)

        qml_path = self.alg._save_style_qml(
            self.layer, os.path.join(out_dir, "out.gpkg"), None, True, self.feedback
        )
        self.assertEqual(qml_path, os.path.join(out_dir, "out.qml"))
        self.assertTrue(os.path.exists(qml_path))
        self.feedback.reportError.assert_not_called()

    def test_saves_other_styles_in_the_processing_temporary_folder(self):
        qml_path = self.alg._save_style_qml(
            self.layer, "", "anaguma", False, self.feedback
        )
        self.assertTrue(os.path.exists(qml_path))
        self.assertEqual(os.path.basename(qml_path), "anaguma.qml")
        self.assertTrue(
            os.path.realpath(qml_path).startswith(
                os.path.realpath(QgsProcessingUtils.tempFolder())
            )
        )

    def test_reports_style_that_could_not_be_saved(self):
        output_path = os.path.join(tempfile.gettempdir(), "no_such_dir_xyz", "out.gpkg")

        qml_path = self.alg._save_style_qml(
            self.layer, output_path, None, True, self.feedback
        )
        self.assertIsNone(qml_path)
        self.feedback.reportError.assert_called_once()

    def test_removes_temporary_file_when_saving_fails(self):
        layer = MagicMock()
        layer.saveNamedStyle.return_value = ("ERROR: Failed to save", False)

        qml_path = self.alg._save_style_qml(layer, "", None, False, self.feedback)
        self.assertIsNone(qml_path)
        self.assertFalse(os.path.exists(layer.saveNamedStyle.call_args[0][0]))


class TestCreateArcgisVectorLayer(unittest.TestCase):
    """Tests for MOELoaderAlgorithm._create_arcgis_vector_layer"""

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.feedback = MagicMock()

    @patch("data_loader.algorithm.QgsVectorLayer")
    def test_returns_layer_when_valid(self, mock_layer_cls):
        mock_layer = MagicMock()
        mock_layer.isValid.return_value = True
        mock_layer_cls.return_value = mock_layer

        result = self.alg._create_arcgis_vector_layer(
            "https://example.com/FeatureServer/0", "test_layer", self.feedback
        )
        self.assertIsNotNone(result)
        mock_layer_cls.assert_called_once_with(
            "url='https://example.com/FeatureServer/0'",
            "test_layer",
            "arcgisfeatureserver",
        )

    @patch("data_loader.algorithm.QgsVectorLayer")
    def test_limits_the_layer_to_the_extent(self, mock_layer_cls):
        mock_layer_cls.return_value.isValid.return_value = True

        self.alg._create_arcgis_vector_layer(
            "https://example.com/FeatureServer/0",
            "test_layer",
            self.feedback,
            extent=QgsRectangle(139.69, 35.65, 139.78, 35.72),
        )
        mock_layer_cls.assert_called_once_with(
            "url='https://example.com/FeatureServer/0' bbox='139.69,35.65,139.78,35.72'",
            "test_layer",
            "arcgisfeatureserver",
        )

    @patch("data_loader.algorithm.QgsVectorLayer")
    def test_filters_the_layer(self, mock_layer_cls):
        mock_layer_cls.return_value.isValid.return_value = True

        for extent, uri in (
            (None, "url='https://example.com/FeatureServer/0'"),
            (
                QgsRectangle(139.69, 35.65, 139.78, 35.72),
                "url='https://example.com/FeatureServer/0' "
                "bbox='139.69,35.65,139.78,35.72'",
            ),
        ):
            with self.subTest(extent=extent):
                self.alg._create_arcgis_vector_layer(
                    "https://example.com/FeatureServer/0",
                    "test_layer",
                    self.feedback,
                    extent=extent,
                    where="com_02 = 'コナラ－クリ群集'",
                )
                # The rest of the URI is the clause, quotes included
                mock_layer_cls.assert_called_with(
                    f"{uri} sql=com_02 = 'コナラ－クリ群集'",
                    "test_layer",
                    "arcgisfeatureserver",
                )

    @patch("data_loader.algorithm.QgsVectorLayer")
    def test_raises_when_invalid(self, mock_layer_cls):
        mock_layer = MagicMock()
        mock_layer.isValid.return_value = False
        mock_layer_cls.return_value = mock_layer

        with self.assertRaises(QgsProcessingException):
            self.alg._create_arcgis_vector_layer(
                "https://example.com/FeatureServer/0", "test_layer", self.feedback
            )


class _MockedServiceTestCase(unittest.TestCase):
    """Runs the algorithm against a memory layer standing in for the ArcGIS service."""

    # so4 is served in JGD2000 geographic coordinates
    SOURCE_CRS = "EPSG:4612"
    SOURCE_X, SOURCE_Y = 139.871853, 33.170186

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        start_app()
        if not QgsCoordinateReferenceSystem("EPSG:6691").isValid():
            raise unittest.SkipTest("PROJ database not available")

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.alg.initAlgorithm()
        self.context = QgsProcessingContext()
        self.feedback = MagicMock()
        self.feedback.isCanceled.return_value = False

        self.source = QgsVectorLayer(
            f"Point?crs={self.SOURCE_CRS}&field=name:string", "source", "memory"
        )
        feature = QgsFeature(self.source.fields())
        feature.setAttributes(["a"])
        feature.setGeometry(
            QgsGeometry.fromPointXY(QgsPointXY(self.SOURCE_X, self.SOURCE_Y))
        )
        self.source.dataProvider().addFeatures([feature])

        meta = {"spatialReference": {"wkid": 4612}}
        patcher = patch.multiple(
            self.alg,
            _resolve_layer_url_and_meta=MagicMock(
                return_value=("https://example.com/FeatureServer/0", meta, meta)
            ),
            _create_arcgis_vector_layer=MagicMock(return_value=self.source),
            _open_feature_stream=MagicMock(
                return_value=list(self.source.getFeatures())
            ),
            _save_style_qml=MagicMock(return_value=None),
            # Only _check_where requests it, the metadata being mocked above
            _fetch_json=MagicMock(return_value={"count": 1}),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def _save_to_file(self, parameters):
        return self.alg._save_to_file(
            "https://example.com/FeatureServer",
            parameters,
            self.context,
            self.feedback,
            dataset={"name": "test"},
            dataset_key="test",
        )

    def _load_as_arcgis_layer(self, parameters):
        return self.alg._load_as_arcgis_layer(
            "https://example.com/FeatureServer",
            {"name": "test"},
            False,
            None,
            parameters,
            self.context,
            self.feedback,
        )


class TestOutputCrs(_MockedServiceTestCase):
    """The CRS parameter must reproject saved features, never relabel them."""

    def _save(self, crs):
        results = self._save_to_file({"CRS": crs, "OUTPUT": "TEMPORARY_OUTPUT"})
        return self.context.temporaryLayerStore().mapLayer(results["OUTPUT"])

    @staticmethod
    def _first_point(layer):
        return next(layer.getFeatures()).geometry().asPoint()

    def test_output_crs_reprojects_features(self):
        output = self._save("EPSG:6691")

        expected = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(self.SOURCE_CRS),
            QgsCoordinateReferenceSystem("EPSG:6691"),
            QgsCoordinateTransformContext(),
        ).transform(QgsPointXY(self.SOURCE_X, self.SOURCE_Y))
        point = self._first_point(output)
        self.assertEqual(output.crs().authid(), "EPSG:6691")
        self.assertAlmostEqual(point.x(), expected.x(), places=3)
        self.assertAlmostEqual(point.y(), expected.y(), places=3)

    def test_no_output_crs_keeps_source_coordinates(self):
        output = self._save(None)

        point = self._first_point(output)
        self.assertEqual(output.crs().authid(), self.SOURCE_CRS)
        self.assertAlmostEqual(point.x(), self.SOURCE_X)
        self.assertAlmostEqual(point.y(), self.SOURCE_Y)

    def test_arcgis_layer_keeps_service_crs(self):
        self._load_as_arcgis_layer({"CRS": "EPSG:6691"})

        self.assertEqual(self.source.crs().authid(), self.SOURCE_CRS)
        self.feedback.pushWarning.assert_called_once()


class TestExtent(_MockedServiceTestCase):
    """Only the features in the extent are requested, in the CRS of the service."""

    # Around the feature of the stand-in service
    IN_SOURCE_CRS = "139.8,139.9,33.1,33.2 [EPSG:4612]"
    WEB_MERCATOR = QgsRectangle(15570000, 3917000, 15572000, 3919000)

    def _requested_extents(self):
        return [
            mock.call_args.kwargs["extent"]
            for mock in (
                self.alg._create_arcgis_vector_layer,
                self.alg._open_feature_stream,
            )
        ]

    def test_extent_is_transformed_to_the_service_crs(self):
        r = self.WEB_MERCATOR
        extent = (
            f"{r.xMinimum()},{r.xMaximum()},{r.yMinimum()},{r.yMaximum()} [EPSG:3857]"
        )
        self._save_to_file({"EXTENT": extent, "OUTPUT": "TEMPORARY_OUTPUT"})

        expected = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:3857"),
            QgsCoordinateReferenceSystem(self.SOURCE_CRS),
            QgsCoordinateTransformContext(),
        ).transformBoundingBox(self.WEB_MERCATOR)
        for requested in self._requested_extents():
            self.assertTrue(
                requested.contains(QgsPointXY(self.SOURCE_X, self.SOURCE_Y))
            )
            for name in ("xMinimum", "yMinimum", "xMaximum", "yMaximum"):
                self.assertAlmostEqual(
                    getattr(requested, name)(), getattr(expected, name)(), places=7
                )

    def test_extent_in_the_service_crs_is_used_as_is(self):
        self._save_to_file({"EXTENT": self.IN_SOURCE_CRS, "OUTPUT": "TEMPORARY_OUTPUT"})

        for requested in self._requested_extents():
            self.assertEqual(requested, QgsRectangle(139.8, 33.1, 139.9, 33.2))

    def test_arcgis_layer_is_limited_to_the_extent(self):
        self._load_as_arcgis_layer({"EXTENT": self.IN_SOURCE_CRS})

        requested = self.alg._create_arcgis_vector_layer.call_args.kwargs["extent"]
        self.assertEqual(requested, QgsRectangle(139.8, 33.1, 139.9, 33.2))
        self.feedback.pushWarning.assert_not_called()

    def test_no_extent_loads_everything(self):
        self._save_to_file({"OUTPUT": "TEMPORARY_OUTPUT"})
        self._load_as_arcgis_layer({})

        for mock in (
            self.alg._create_arcgis_vector_layer,
            self.alg._open_feature_stream,
        ):
            for call in mock.call_args_list:
                self.assertIsNone(call.kwargs["extent"])
        self.feedback.pushWarning.assert_not_called()

    def test_extent_needs_the_service_crs(self):
        self.alg._resolve_layer_url_and_meta.return_value = (
            "https://example.com/FeatureServer/0",
            {},
            {},
        )
        parameters = {"EXTENT": self.IN_SOURCE_CRS, "OUTPUT": "TEMPORARY_OUTPUT"}
        for load in (self._save_to_file, self._load_as_arcgis_layer):
            with self.subTest(load=load.__name__):
                with self.assertRaises(QgsProcessingException):
                    load(parameters)

    def test_warns_when_no_feature_is_in_the_extent(self):
        self.alg._open_feature_stream.return_value = []
        self._save_to_file({"EXTENT": self.IN_SOURCE_CRS, "OUTPUT": "TEMPORARY_OUTPUT"})

        self.feedback.pushWarning.assert_called_once()

    def test_warns_when_the_arcgis_layer_has_no_feature_in_the_extent(self):
        empty = QgsVectorLayer(f"Point?crs={self.SOURCE_CRS}", "empty", "memory")
        self.alg._create_arcgis_vector_layer.return_value = empty
        self._load_as_arcgis_layer({"EXTENT": self.IN_SOURCE_CRS})

        self.feedback.pushWarning.assert_called_once()


class TestWhere(_MockedServiceTestCase):
    """The service selects the features matching the WHERE clause."""

    def _loads(self):
        return (
            (self._save_to_file, self.alg._open_feature_stream),
            (self._load_as_arcgis_layer, self.alg._create_arcgis_vector_layer),
        )

    def test_clause_is_sent_to_the_service(self):
        for load, request in self._loads():
            with self.subTest(load=load.__name__):
                load({"WHERE": WHERE_EXAMPLE, "OUTPUT": "TEMPORARY_OUTPUT"})
                self.assertEqual(request.call_args.kwargs["where"], WHERE_EXAMPLE)
        # Also when QGIS opens the layer for its fields before the download
        for call in self.alg._create_arcgis_vector_layer.call_args_list:
            self.assertEqual(call.kwargs["where"], WHERE_EXAMPLE)

    def test_no_clause_loads_everything(self):
        for load, request in self._loads():
            with self.subTest(load=load.__name__):
                load({"WHERE": "", "OUTPUT": "TEMPORARY_OUTPUT"})
                self.assertIsNone(request.call_args.kwargs["where"])
        self.alg._fetch_json.assert_not_called()
        self.feedback.pushWarning.assert_not_called()

    def test_mistake_fails_before_the_layer_is_opened(self):
        self.alg._fetch_json.side_effect = QgsProcessingException(
            "Failed to check the filter 'nofield = 1': 500 ..."
        )
        for load, _ in self._loads():
            with self.subTest(load=load.__name__):
                with self.assertRaises(QgsProcessingException):
                    load({"WHERE": "nofield = 1", "OUTPUT": "TEMPORARY_OUTPUT"})
        self.alg._create_arcgis_vector_layer.assert_not_called()
        self.alg._open_feature_stream.assert_not_called()

    def test_warns_when_no_feature_matches(self):
        self.alg._open_feature_stream.return_value = []
        self._save_to_file({"WHERE": WHERE_EXAMPLE, "OUTPUT": "TEMPORARY_OUTPUT"})

        self.feedback.pushWarning.assert_called_once_with(
            "No features match the filter."
        )

    def test_warns_when_the_arcgis_layer_has_no_matching_feature(self):
        empty = QgsVectorLayer(f"Point?crs={self.SOURCE_CRS}", "empty", "memory")
        self.alg._create_arcgis_vector_layer.return_value = empty
        self._load_as_arcgis_layer(
            {"WHERE": WHERE_EXAMPLE, "EXTENT": TestExtent.IN_SOURCE_CRS}
        )

        self.feedback.pushWarning.assert_called_once_with(
            "No features in the extent match the filter."
        )

    def test_processing_passes_the_clause_on(self):
        self.alg.processAlgorithm(
            {
                "DATASET": "anaguma",
                "WHERE": WHERE_EXAMPLE,
                "OUTPUT": "TEMPORARY_OUTPUT",
            },
            self.context,
            self.feedback,
        )
        self.assertEqual(
            self.alg._open_feature_stream.call_args.kwargs["where"], WHERE_EXAMPLE
        )


class TestFailures(_MockedServiceTestCase):
    """Failures must fail the algorithm instead of ending as a success."""

    def test_unavailable_service_fails_the_algorithm(self):
        self.alg._resolve_layer_url_and_meta.side_effect = QgsProcessingException(
            "Failed to fetch FeatureServer metadata: 499 Token Required"
        )
        for mode in ({}, {"ADD_AS_ARCGIS_LAYER": True}):
            parameters = {"CATEGORY": 1, "OUTPUT": "TEMPORARY_OUTPUT", **mode}
            with self.subTest(mode=mode), self.assertRaises(QgsProcessingException):
                self.alg.processAlgorithm(parameters, self.context, self.feedback)

    def test_arcgis_layer_errors_are_not_swallowed(self):
        self.alg._create_arcgis_vector_layer.side_effect = QgsProcessingException(
            "Failed to load layer"
        )
        with self.assertRaises(QgsProcessingException):
            self._load_as_arcgis_layer({})

    def test_reprojecting_from_an_unknown_crs_fails(self):
        self.alg._resolve_layer_url_and_meta.return_value = (
            "https://example.com/FeatureServer/0",
            {},
            {},
        )
        self.source.setCrs(QgsCoordinateReferenceSystem())

        with self.assertRaises(QgsProcessingException):
            self._save_to_file({"CRS": "EPSG:6691", "OUTPUT": "TEMPORARY_OUTPUT"})


class TestServiceUrl(_MockedServiceTestCase):
    """The service and the layer name follow the selected dataset and prefecture."""

    TOKYO = (
        "https://svr-moej.gisservice.jp/arcgis/rest/services/Hosted/"
        "veg50000_13tokyo/FeatureServer"
    )

    def _run(self, **parameters):
        parameters = {"OUTPUT": "TEMPORARY_OUTPUT", **parameters}
        return self.alg.processAlgorithm(parameters, self.context, self.feedback)

    def _requested_url(self):
        return self.alg._resolve_layer_url_and_meta.call_args[0][0]

    def test_by_prefecture_code(self):
        self._run(DATASET="vg_50000", PREFECTURE_CODE="13")
        self.assertEqual(self._requested_url(), self.TOKYO)

    def test_by_positions(self):
        self._run(CATEGORY=VG_50000, PREFECTURE=12)
        self.assertEqual(self._requested_url(), self.TOKYO)

    def test_by_dataset_id(self):
        self._run(CATEGORY=VG_50000, DATASET="anaguma")
        self.assertEqual(self._requested_url(), DATASETS["anaguma"]["url"])

    def test_layer_name_has_the_prefecture(self):
        results = self._run(
            DATASET="vg_50000", PREFECTURE_CODE="1", ADD_AS_ARCGIS_LAYER=True
        )
        details = self.context.layerToLoadOnCompletionDetails(results["OUTPUT"])
        self.assertEqual(details.name, "北海道_現存植生図（1/50,000）")


class TestResultOutputs(_MockedServiceTestCase):
    """Both modes tell how many features were loaded, from where, and how to
    credit them."""

    ANAGUMA_CREDIT = (
        'Source: "中大型哺乳類分布調査（アナグマ）" (環境省) '
        "(https://geoportal.env.go.jp/datasets/01ca18d97eca4ca0863b677fffb4df56/about)"
        ", CC BY 4.0"
    )

    def _run(self, **parameters):
        parameters = {"DATASET": "anaguma", **parameters}
        return self.alg.processAlgorithm(parameters, self.context, self.feedback)

    def _assert_outputs(self, results, feature_count):
        self.assertEqual(results["FEATURE_COUNT"], feature_count)
        self.assertEqual(results["SOURCE_URL"], "https://example.com/FeatureServer/0")
        self.assertEqual(results["ATTRIBUTION"], self.ANAGUMA_CREDIT)

    def test_saved_features(self):
        self._assert_outputs(self._run(OUTPUT="TEMPORARY_OUTPUT"), 1)

    def test_no_saved_feature(self):
        self.alg._open_feature_stream.return_value = []
        self._assert_outputs(self._run(OUTPUT="TEMPORARY_OUTPUT"), 0)

    def test_arcgis_layer(self):
        self._assert_outputs(self._run(ADD_AS_ARCGIS_LAYER=True), 1)

    def test_outputs_are_defined(self):
        for name, output_type in (
            ("FEATURE_COUNT", QgsProcessingOutputNumber),
            ("SOURCE_URL", QgsProcessingOutputString),
            ("ATTRIBUTION", QgsProcessingOutputString),
        ):
            with self.subTest(output=name):
                self.assertIsInstance(self.alg.outputDefinition(name), output_type)


class TestAttribution(_InitializedAlgorithmTestCase):
    """The credit line follows the citation example of the terms of use of
    the Biodiversity Center: the title, credit and page of the dataset."""

    def test_english(self):
        self.assertEqual(
            self.alg._attribution(DATASETS["veg2024bk1"], None),
            'Source: "現存植生図2024_北海道ブロック" (環境省 生物多様性センター) '
            "(https://geoportal.env.go.jp/datasets/ceb726273cc94ccfb4fc9eab9e6d244a/about)"
            ", CC BY 4.0",
        )

    def test_japanese(self):
        _install_japanese(self)
        self.assertEqual(
            self.alg._attribution(DATASETS["veg2024bk1"], None),
            "出典：「現存植生図2024_北海道ブロック」(環境省 生物多様性センター) "
            "(https://geoportal.env.go.jp/datasets/ceb726273cc94ccfb4fc9eab9e6d244a/about)"
            " CC BY 4.0",
        )

    def test_page_of_the_prefecture(self):
        tokyo = list(PREFECTURES).index("13")
        self.assertEqual(
            self.alg._attribution(DATASETS["vg_50000"], tokyo),
            'Source: "現存植生図50000_13東京都" (環境省) '
            "(https://geoportal.env.go.jp/datasets/209f2ffe1be64ac381d49db973d57a91/about)"
            ", CC BY 4.0",
        )

    def test_every_dataset_and_prefecture(self):
        for key, dataset in DATASETS.items():
            prefectures = (
                range(len(PREFECTURES)) if dataset["has_prefecture"] else [None]
            )
            for pref_idx in prefectures:
                with self.subTest(dataset=key, prefecture=pref_idx):
                    self.assertRegex(
                        self.alg._attribution(dataset, pref_idx),
                        r'^Source: "[^"{}]+" \([^)]+\) '
                        r"\(https://geoportal\.env\.go\.jp/datasets/[0-9a-f]{32}/about\)"
                        r", CC BY 4\.0$",
                    )


class TestLayerLoading(_MockedServiceTestCase):
    """processAlgorithm runs in a worker thread and must not touch the project."""

    def test_arcgis_layer_is_handed_to_the_context(self):
        layers_before = QgsProject.instance().count()
        results = self._load_as_arcgis_layer({})
        layer_id = results["OUTPUT"]

        self.assertEqual(set(results), {"OUTPUT", "FEATURE_COUNT", "SOURCE_URL"})
        self.assertEqual(QgsProject.instance().count(), layers_before)
        self.assertIs(
            self.context.temporaryLayerStore().mapLayer(layer_id), self.source
        )
        self.assertTrue(self.context.willLoadLayerOnCompletion(layer_id))
        details = self.context.layerToLoadOnCompletionDetails(layer_id)
        self.assertEqual(details.name, "test")

    def test_registered_output_gets_name_and_style(self):
        fd, qml_path = tempfile.mkstemp(suffix=".qml")
        os.close(fd)
        self.addCleanup(os.remove, qml_path)
        self.alg._save_style_qml.return_value = qml_path
        output = QgsProcessingOutputLayerDefinition(
            "TEMPORARY_OUTPUT", QgsProject.instance()
        )

        layers_before = QgsProject.instance().count()
        results = self._save_to_file({"OUTPUT": output})

        self.assertEqual(QgsProject.instance().count(), layers_before)
        self.assertEqual(results["STYLE"], qml_path)
        details = self.context.layerToLoadOnCompletionDetails(results["OUTPUT"])
        self.assertEqual(details.name, "test")
        self.assertIsInstance(details.postProcessor(), _StylePostProcessor)
        self.assertEqual(details.postProcessor().qml_path, qml_path)

    def test_unregistered_output_is_not_loaded_but_gets_a_style(self):
        self.alg._save_style_qml.return_value = "/tmp/style.qml"
        results = self._save_to_file({"OUTPUT": "TEMPORARY_OUTPUT"})

        self.assertFalse(self.context.willLoadLayerOnCompletion(results["OUTPUT"]))
        self.assertEqual(results["STYLE"], "/tmp/style.qml")


class _SavedStyleTestCase(_MockedServiceTestCase):
    """Saves the style of the stand-in service layer for real."""

    def setUp(self):
        super().setUp()
        self.out_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.out_dir)

        # The real method, which saves the style of the stand-in service layer
        self.style_files = []

        def save_style_qml(*args):
            qml_path = MOELoaderAlgorithm._save_style_qml(self.alg, *args)
            self.style_files.append(qml_path)
            return qml_path

        self.alg._save_style_qml.side_effect = save_style_qml

    def _save(self, output, color):
        self.source.renderer().symbol().setColor(color)
        return self._save_to_file({"OUTPUT": output})


class TestStyleInOutput(_SavedStyleTestCase):
    """A .qml next to a GeoPackage is shared by all of its tables, so the style
    must be stored in the table itself."""

    @staticmethod
    def _reopened_color(source):
        # Keep a reference: the renderer is deleted along with its layer
        layer = QgsVectorLayer(source, "reopened", "ogr")
        return layer.renderer().symbol().color()

    def _qml_files(self):
        return [name for name in os.listdir(self.out_dir) if name.endswith(".qml")]

    def test_tables_of_one_geopackage_keep_their_own_style(self):
        gpkg = os.path.join(self.out_dir, "two.gpkg")
        self._save(gpkg, QColor(255, 0, 0))
        self._save(f"ogr:dbname='{gpkg}' table=\"second\" (geom)", QColor(0, 0, 255))

        self.assertEqual(
            self._reopened_color(f"{gpkg}|layername=two"), QColor(255, 0, 0)
        )
        self.assertEqual(
            self._reopened_color(f"{gpkg}|layername=second"), QColor(0, 0, 255)
        )
        self.assertEqual(self._qml_files(), [])
        self.feedback.reportError.assert_not_called()

    def test_style_of_a_geopackage_is_returned_from_the_temporary_folder(self):
        results = self._save(os.path.join(self.out_dir, "out.gpkg"), QColor(255, 0, 0))

        self.assertEqual(self.style_files, [results["STYLE"]])
        self.assertTrue(os.path.exists(results["STYLE"]))
        self.assertEqual(self._qml_files(), [])

    def test_loaded_geopackage_output_gets_the_style(self):
        gpkg = os.path.join(self.out_dir, "out.gpkg")
        output = QgsProcessingOutputLayerDefinition(gpkg, QgsProject.instance())
        results = self._save(output, QColor(1, 2, 3))

        details = self.context.layerToLoadOnCompletionDetails(results["OUTPUT"])
        loaded = QgsVectorLayer("Point?crs=EPSG:4326", "loaded", "memory")
        details.postProcessor().postProcessLayer(loaded, self.context, self.feedback)
        self.assertEqual(loaded.renderer().symbol().color(), QColor(1, 2, 3))
        # Still there for the caller, which gets it as STYLE
        self.assertEqual(details.postProcessor().qml_path, results["STYLE"])
        self.assertTrue(os.path.exists(results["STYLE"]))
        self.assertEqual(self._qml_files(), [])

    def test_other_formats_keep_the_style_next_to_the_file(self):
        shp = os.path.join(self.out_dir, "out.shp")
        results = self._save(shp, QColor(0, 128, 0))

        self.assertEqual(self._qml_files(), ["out.qml"])
        self.assertEqual(results["STYLE"], os.path.join(self.out_dir, "out.qml"))
        self.assertEqual(self._reopened_color(shp), QColor(0, 128, 0))


class TestStyleOutput(_SavedStyleTestCase):
    """processing.run() and Mapsuke open OUTPUT without its saved style: they
    apply STYLE themselves."""

    COLOR = QColor(1, 2, 3)
    ANAGUMA = list(DATASETS).index("anaguma")

    def _assert_style_applies(self, results):
        layer = QgsProcessingUtils.mapLayerFromString(results["OUTPUT"], self.context)
        self.assertIsNotNone(layer)
        self.assertNotEqual(layer.renderer().symbol().color(), self.COLOR)

        message, ok = layer.loadNamedStyle(results["STYLE"])
        self.assertTrue(ok, message)
        self.assertEqual(layer.renderer().symbol().color(), self.COLOR)

    def test_temporary_layer(self):
        self._assert_style_applies(self._save("TEMPORARY_OUTPUT", self.COLOR))

    def test_geopackage(self):
        gpkg = os.path.join(self.out_dir, "out.gpkg")
        self._assert_style_applies(self._save(gpkg, self.COLOR))

    def test_process_algorithm_returns_the_style(self):
        self.source.renderer().symbol().setColor(self.COLOR)
        parameters = {"CATEGORY": self.ANAGUMA, "OUTPUT": "TEMPORARY_OUTPUT"}
        results = self.alg.processAlgorithm(parameters, self.context, self.feedback)

        self.assertIn("STYLE", results)
        self._assert_style_applies(results)

    def test_arcgis_layer_has_no_style_output(self):
        parameters = {"CATEGORY": self.ANAGUMA, "ADD_AS_ARCGIS_LAYER": True}
        results = self.alg.processAlgorithm(parameters, self.context, self.feedback)

        self.assertNotIn("STYLE", results)

    def test_style_is_an_output_of_the_algorithm(self):
        self.assertIsInstance(
            self.alg.outputDefinition("STYLE"), QgsProcessingOutputFile
        )


class TestSaveStyleInOutput(unittest.TestCase):
    """_save_style_in_output must work on every QGIS 3.44 and report failures."""

    def setUp(self):
        self.alg = MOELoaderAlgorithm()
        self.feedback = MagicMock()

    @staticmethod
    def _layer(save_method):
        layer = MagicMock(spec=["loadNamedStyle", "source", save_method])
        layer.loadNamedStyle.return_value = ("", True)
        return layer

    def test_uses_the_older_api_on_qgis_3_44_0(self):
        layer = self._layer("saveStyleToDatabase")
        layer.saveStyleToDatabase.return_value = ""

        self.alg._save_style_in_output(layer, "style.qml", "name", self.feedback)
        layer.saveStyleToDatabase.assert_called_once_with("name", "", True, "")
        self.feedback.reportError.assert_not_called()

    def test_reports_a_style_that_could_not_be_stored(self):
        layer = self._layer("saveStyleToDatabaseV2")
        layer.saveStyleToDatabaseV2.return_value = (None, "database is locked")

        self.alg._save_style_in_output(layer, "style.qml", "name", self.feedback)
        self.feedback.reportError.assert_called_once()

    def test_reports_a_style_that_could_not_be_read(self):
        layer = self._layer("saveStyleToDatabaseV2")
        layer.loadNamedStyle.return_value = ("broken QML", False)

        self.alg._save_style_in_output(layer, "style.qml", "name", self.feedback)
        layer.saveStyleToDatabaseV2.assert_not_called()
        self.feedback.reportError.assert_called_once()


class TestStylePostProcessor(unittest.TestCase):
    """_StylePostProcessor must apply the QML and report the actual outcome."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        start_app()

    def setUp(self):
        self.layer = QgsVectorLayer("Point?crs=EPSG:4326", "layer", "memory")
        self.feedback = MagicMock()
        fd, self.qml_path = tempfile.mkstemp(suffix=".qml")
        os.close(fd)
        self.addCleanup(
            lambda: os.path.exists(self.qml_path) and os.remove(self.qml_path)
        )

    def test_applies_style(self):
        styled = QgsVectorLayer("Point?crs=EPSG:4326", "styled", "memory")
        styled.renderer().symbol().setColor(QColor(12, 34, 56))
        styled.saveNamedStyle(self.qml_path)

        _StylePostProcessor(self.qml_path).postProcessLayer(
            self.layer, None, self.feedback
        )
        self.assertEqual(self.layer.renderer().symbol().color(), QColor(12, 34, 56))
        self.feedback.pushInfo.assert_called_once()
        self.feedback.pushWarning.assert_not_called()

    def test_reports_broken_style(self):
        with open(self.qml_path, "w", encoding="utf-8") as f:
            f.write("<qgis><renderer-v2")

        _StylePostProcessor(self.qml_path).postProcessLayer(
            self.layer, None, self.feedback
        )
        self.feedback.pushWarning.assert_called_once()

    def test_keeps_the_style_file(self):
        # Also returned as STYLE, for callers that load the output themselves
        self.layer.saveNamedStyle(self.qml_path)

        _StylePostProcessor(self.qml_path).postProcessLayer(
            self.layer, None, self.feedback
        )
        self.assertTrue(os.path.exists(self.qml_path))


if __name__ == "__main__":
    unittest.main()
