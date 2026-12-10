import os
import re
import unittest

from data_loader.settings_datasets import DATASETS
from data_loader.settings_prefecture import PREFECTURE_NAMES_EN, PREFECTURES

# Every dataset published so far, in order: add new ones at the end
PUBLISHED_IDS = [
    "vg_50000",
    "veg2024bk1",
    "veg2024bk2",
    "veg2024bk3",
    "veg2024bk4",
    "veg2024bk5",
    "veg2024bk6",
    "veg2024bk7",
    "veg2024bk8",
    "anaguma",
    "kitune",
    "tanuki",
    "kiso2nd_bear5k",
    "so4",
    "sa4",
    "sb5",
    "NtVeg2024",
    "mo4_v2",
    "mo5_v5",
    "bear1993_10k",
    "bear2002_10k",
    "bear2004_5k",
    "bear2019_5k",
    "kiso2nd_deer5km",
    "kiso6th_deer5km",
]


class TestDatasets(unittest.TestCase):
    """Test DATASETS structure and consistency"""

    def test_datasets_not_empty(self):
        """Verify that datasets are not empty"""
        self.assertGreater(len(DATASETS), 0, "DATASETS must contain at least one entry")

    def test_dataset_required_keys(self):
        """Verify that all datasets have required keys"""
        required_keys = {"name", "url", "has_prefecture"}
        for dataset_key, dataset in DATASETS.items():
            with self.subTest(dataset=dataset_key):
                self.assertIsInstance(dataset, dict, f"{dataset_key} must be a dict")
                missing_keys = required_keys - dataset.keys()
                self.assertEqual(
                    set(),
                    missing_keys,
                    f"{dataset_key} is missing required keys: {missing_keys}",
                )

    def test_dataset_name_is_string(self):
        """Verify that dataset names are strings"""
        for dataset_key, dataset in DATASETS.items():
            with self.subTest(dataset=dataset_key):
                self.assertIsInstance(
                    dataset["name"],
                    str,
                    f"{dataset_key}: name must be a string",
                )
                self.assertGreater(
                    len(dataset["name"]),
                    0,
                    f"{dataset_key}: name must not be empty",
                )

    def test_dataset_url_format(self):
        """Verify dataset URL format"""
        for dataset_key, dataset in DATASETS.items():
            with self.subTest(dataset=dataset_key):
                url = dataset["url"]
                self.assertIsInstance(url, str, f"{dataset_key}: url must be a string")
                self.assertTrue(
                    url.startswith("https://"),
                    f"{dataset_key}: url must start with https://",
                )
                self.assertTrue(
                    "/FeatureServer" in url,
                    f"{dataset_key}: url must contain /FeatureServer",
                )

    def test_dataset_has_prefecture_type(self):
        """Verify that has_prefecture is a boolean type"""
        for dataset_key, dataset in DATASETS.items():
            with self.subTest(dataset=dataset_key):
                self.assertIsInstance(
                    dataset["has_prefecture"],
                    bool,
                    f"{dataset_key}: has_prefecture must be boolean",
                )

    def test_prefecture_aware_url_contains_placeholder(self):
        """Verify that prefecture-aware dataset URLs contain {pref_code}"""
        for dataset_key, dataset in DATASETS.items():
            if dataset["has_prefecture"]:
                with self.subTest(dataset=dataset_key):
                    self.assertIn(
                        "{pref_code}",
                        dataset["url"],
                        f"{dataset_key}: Prefecture-aware dataset must include {{pref_code}} in URL",
                    )

    def test_non_prefecture_url_no_placeholder(self):
        """Verify that non-prefecture dataset URLs do not contain {pref_code}"""
        for dataset_key, dataset in DATASETS.items():
            if not dataset["has_prefecture"]:
                with self.subTest(dataset=dataset_key):
                    self.assertNotIn(
                        "{pref_code}",
                        dataset["url"],
                        f"{dataset_key}: Non-prefecture dataset must not include {{pref_code}} in URL",
                    )

    def test_dataset_names_unique(self):
        """Verify that dataset names are unique"""
        names = [dataset["name"] for dataset in DATASETS.values()]
        unique_names = set(names)
        duplicates = [name for name in names if names.count(name) > 1]
        self.assertEqual(
            len(names),
            len(unique_names),
            f"Dataset names must be unique. Duplicates: {set(duplicates)}",
        )

    def test_prefecture_placeholder_format(self):
        """Verify that URL prefecture placeholder has correct format"""
        allowed_placeholders = {"{pref_code}", "{pref_name}"}
        for dataset_key, dataset in DATASETS.items():
            if dataset["has_prefecture"]:
                with self.subTest(dataset=dataset_key):
                    url = dataset["url"]
                    # Verify that {pref_code} appears exactly once
                    count = url.count("{pref_code}")
                    self.assertEqual(
                        count,
                        1,
                        f"{dataset_key}: URL must contain exactly one {{pref_code}} placeholder",
                    )
                    # Verify only allowed placeholders exist
                    placeholders = set(re.findall(r"\{[^}]+\}", url))
                    unexpected = placeholders - allowed_placeholders
                    self.assertEqual(
                        set(),
                        unexpected,
                        f"{dataset_key}: URL contains unexpected placeholders: {unexpected}",
                    )

    def test_published_ids_keep_their_order(self):
        """CATEGORY selects by position and DATASET by key: saved models and
        scripts must keep loading the same datasets"""
        self.assertEqual(list(DATASETS)[: len(PUBLISHED_IDS)], PUBLISHED_IDS)

    def test_every_dataset_has_what_its_credit_line_needs(self):
        """The title, credit and ID of the page of the dataset on MOE GeoPortal"""
        for dataset_key, dataset in DATASETS.items():
            with self.subTest(dataset=dataset_key):
                self.assertTrue(dataset["title"])
                self.assertTrue(dataset["credit"])
                if dataset["has_prefecture"]:
                    # One page per prefecture
                    self.assertIn("{pref_code}", dataset["title"])
                    self.assertIn("{prefecture}", dataset["title"])
                    self.assertEqual(list(dataset["item_ids"]), list(PREFECTURES))
                    item_ids = dataset["item_ids"].values()
                else:
                    item_ids = [dataset["item_id"]]
                for item_id in item_ids:
                    self.assertRegex(item_id, r"^[0-9a-f]{32}$")

    def test_item_ids_unique(self):
        """Every dataset, and prefecture, has its own page"""
        item_ids = []
        for dataset in DATASETS.values():
            item_ids.extend(dataset.get("item_ids", {}).values())
            if "item_id" in dataset:
                item_ids.append(dataset["item_id"])
        self.assertEqual(len(item_ids), len(set(item_ids)))

    def test_dataset_style_files_exist(self):
        """Verify that the style file of each dataset is bundled"""
        styles_dir = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "data_loader", "styles"
        )
        for dataset_key, dataset in DATASETS.items():
            if "style" in dataset:
                with self.subTest(dataset=dataset_key):
                    self.assertTrue(
                        os.path.isfile(os.path.join(styles_dir, dataset["style"])),
                        f"{dataset_key}: style file {dataset['style']} is missing",
                    )


class TestPrefectures(unittest.TestCase):
    """Test PREFECTURES structure and consistency"""

    def test_prefectures_not_empty(self):
        """Verify that prefecture data is not empty"""
        self.assertEqual(
            len(PREFECTURES), 47, "PREFECTURES must contain exactly 47 entries"
        )

    def test_no_placeholder_prefecture(self):
        """Verify that placeholder prefecture (00) does not exist"""
        self.assertNotIn("00", PREFECTURES, "Prefecture code '00' must not exist")

    def test_all_prefectures_exist(self):
        """Verify that all 47 prefectures exist"""
        for i in range(1, 48):
            code = f"{i:02d}"
            with self.subTest(code=code):
                self.assertIn(
                    code,
                    PREFECTURES,
                    f"Prefecture code '{code}' must exist",
                )

    def test_prefecture_codes_are_strings(self):
        """Verify that prefecture codes are strings"""
        for code in PREFECTURES.keys():
            with self.subTest(code=code):
                self.assertIsInstance(code, str, f"Code {code} must be a string")
                self.assertEqual(len(code), 2, f"Code {code} must be 2 characters long")
                self.assertTrue(code.isdigit(), f"Code {code} must contain only digits")

    def test_prefecture_names_are_strings(self):
        """Verify that prefecture names are strings"""
        for code, name in PREFECTURES.items():
            with self.subTest(code=code):
                self.assertIsInstance(name, str, f"Name for {code} must be a string")
                self.assertGreater(len(name), 0, f"Name for {code} must not be empty")

    def test_prefecture_names_unique(self):
        """Verify that prefecture names are unique"""
        names = list(PREFECTURES.values())
        unique_names = set(names)
        self.assertEqual(
            len(names),
            len(unique_names),
            "Prefecture names must be unique",
        )

    def test_key_prefectures_present(self):
        """Verify that key prefectures are present"""
        key_prefectures = {
            "01": "北海道",
            "13": "東京都",
            "27": "大阪府",
            "47": "沖縄県",
        }
        for code, expected_name in key_prefectures.items():
            with self.subTest(code=code):
                self.assertIn(code, PREFECTURES, f"Prefecture code '{code}' must exist")
                self.assertEqual(
                    PREFECTURES[code],
                    expected_name,
                    f"Prefecture code '{code}' must be '{expected_name}'",
                )


class TestAlgorithmIntegration(unittest.TestCase):
    """Integration tests related to algorithm implementation"""

    def test_prefecture_url_formatting(self):
        """Verify that URL formatting with prefecture codes works correctly"""
        for dataset_key, dataset in DATASETS.items():
            if dataset["has_prefecture"]:
                with self.subTest(dataset=dataset_key):
                    # Verify that formatting works correctly for each prefecture code
                    for pref_code in ["01", "13", "47"]:
                        try:
                            pref_name = PREFECTURE_NAMES_EN.get(pref_code, "")
                            formatted_url = dataset["url"].format(
                                pref_code=pref_code, pref_name=pref_name
                            )
                            self.assertNotIn(
                                "{pref_code}",
                                formatted_url,
                                f"{dataset_key}: URL formatting failed for {pref_code}",
                            )
                            self.assertIn(
                                pref_code,
                                formatted_url,
                                f"{dataset_key}: Formatted URL must contain {pref_code}",
                            )
                        except KeyError as e:
                            self.fail(
                                f"{dataset_key}: URL formatting failed with KeyError: {e}"
                            )

    def test_vg_50000_url_for_prefecture(self):
        """Verify that vg_50000 URLs point to the veg50000_{code}{name} services"""
        expected = {
            "01": "https://svr-moej.gisservice.jp/arcgis/rest/services/Hosted/veg50000_01hokkaido/FeatureServer",
            "03": "https://svr-moej.gisservice.jp/arcgis/rest/services/Hosted/veg50000_03iwate/FeatureServer",
        }
        url_template = DATASETS["vg_50000"]["url"]
        for pref_code, expected_url in expected.items():
            with self.subTest(pref_code=pref_code):
                self.assertEqual(
                    url_template.format(
                        pref_code=pref_code, pref_name=PREFECTURE_NAMES_EN[pref_code]
                    ),
                    expected_url,
                )

    def test_dataset_count_reasonable(self):
        """Verify that dataset count is reasonable"""
        # Verify that minimum datasets exist
        self.assertGreater(
            len(DATASETS),
            10,
            "Should have more than 10 datasets",
        )

    def test_prefecture_aware_datasets_exist(self):
        """Verify that prefecture-aware datasets exist"""
        prefecture_aware = [ds for ds in DATASETS.values() if ds["has_prefecture"]]
        self.assertGreater(
            len(prefecture_aware),
            0,
            "Should have at least one prefecture-aware dataset",
        )

    def test_non_prefecture_datasets_exist(self):
        """Verify that non-prefecture datasets exist"""
        non_prefecture = [ds for ds in DATASETS.values() if not ds["has_prefecture"]]
        self.assertGreater(
            len(non_prefecture),
            0,
            "Should have at least one non-prefecture dataset",
        )


class TestPrefectureNamesEn(unittest.TestCase):
    """Test PREFECTURE_NAMES_EN structure and consistency"""

    def test_count_matches_prefectures(self):
        """Verify that PREFECTURE_NAMES_EN has exactly 47 entries"""
        self.assertEqual(
            len(PREFECTURE_NAMES_EN),
            47,
            "PREFECTURE_NAMES_EN must contain exactly 47 entries",
        )

    def test_keys_match_prefectures(self):
        """Verify that PREFECTURE_NAMES_EN keys match PREFECTURES keys"""
        self.assertEqual(
            set(PREFECTURE_NAMES_EN.keys()),
            set(PREFECTURES.keys()),
            "PREFECTURE_NAMES_EN keys must match PREFECTURES keys",
        )

    def test_values_are_ascii_lowercase(self):
        """Verify that English names are lowercase ASCII strings"""
        for code, name in PREFECTURE_NAMES_EN.items():
            with self.subTest(code=code):
                self.assertIsInstance(name, str, f"Name for {code} must be a string")
                self.assertGreater(len(name), 0, f"Name for {code} must not be empty")
                self.assertTrue(
                    name.isascii() and name.islower(),
                    f"Name for {code} ('{name}') must be lowercase ASCII",
                )

    def test_values_unique(self):
        """Verify that English prefecture names are unique"""
        names = list(PREFECTURE_NAMES_EN.values())
        unique_names = set(names)
        self.assertEqual(
            len(names),
            len(unique_names),
            "PREFECTURE_NAMES_EN values must be unique",
        )

    def test_key_prefectures_en_present(self):
        """Verify that key prefectures have correct English names"""
        expected = {
            "01": "hokkaido",
            "13": "tokyo",
            "27": "osaka",
            "47": "okinawa",
        }
        for code, expected_name in expected.items():
            with self.subTest(code=code):
                self.assertEqual(
                    PREFECTURE_NAMES_EN[code],
                    expected_name,
                    f"Prefecture code '{code}' must be '{expected_name}'",
                )


if __name__ == "__main__":
    unittest.main()
