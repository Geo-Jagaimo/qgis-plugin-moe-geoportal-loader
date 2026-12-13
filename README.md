# MOE Geoportal Loader

[![日本語ドキュメント](https://img.shields.io/badge/日本語-blue)](README.ja.md)
[![MOE GeoPortal](https://img.shields.io/badge/MOE_GeoPortal-forestgreen)](https://geoportal.env.go.jp/)
[![QGIS Plugin Repository](https://img.shields.io/badge/QGIS_Plugin_Repository-green)](https://plugins.qgis.org/plugins/moe_geoportal_loader/)

![](imgs/icon.png)

## Overview

- This plugin allows you to directly load datasets published on [MOE GeoPortal](https://geoportal.env.go.jp/), a geospatial information portal operated by Japan's Ministry of the Environment, into QGIS.
- It targets datasets with the type "Feature Service" and licensed under CC BY 4.0.

## Features

- Load environmental datasets directly from MOE GeoPortal into QGIS.
- Automatic file and style saving when selecting a dataset and output destination. The style is stored inside GeoPackage files, and as a `.qml` file next to other formats.
- Optional extent to load, such as a rectangle drawn on the map canvas or the extent of a layer: only the features intersecting it are downloaded.
- Optional filter on the attributes, written as the WHERE clause of an ArcGIS query such as `major1 = 7013`: the service selects the features, and only those are downloaded.
- Optional loading as ArcGIS Feature Service layers.
- Integrated into the QGIS Processing Toolbox.

## Datasets

From Python or a model, select a dataset by its ID with the `DATASET` parameter, and a prefecture by its JIS code with `PREFECTURE_CODE`:

```python
processing.run(
    "moe:moe_geoportal_loader",
    {"DATASET": "vg_50000", "PREFECTURE_CODE": "13", "OUTPUT": "TEMPORARY_OUTPUT"},
)
```

To load only some of the features, add a filter with `WHERE`, such as `"WHERE": "major1 = 7013"` for the コナラ－クリ群集 of the 1/50,000 vegetation maps. The fields differ between datasets.

#### Vegetation Maps（10 datasets）

| Dataset                                    | Details                                                                     | ID                        |
| ------------------------------------------ | --------------------------------------------------------------------------- | ------------------------- |
| Existing Vegetation Map（1:50,000）        | by prefecture                                                               | `vg_50000`                |
| Existing Vegetation Map 2024               | Hokkaido, Tohoku, Kanto, Hokuriku, Chubu, Kinki, Chushikoku, Kyushu-Okinawa | `veg2024bk1`–`veg2024bk8` |
| Northern Territory Vegetation Overview Map |                                                                             | `NtVeg2024`               |

#### Mammal Distribution Surveys（10 datasets）

| Dataset                                 | Details                                                                          | ID                                                                             |
| --------------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| Medium/Large Mammal Distribution Survey | Badger, Fox, Raccoon Dog                                                         | `anaguma`, `kitune`, `tanuki`                                                  |
| National Bear Distribution Mesh         | Basic Survey 1980, Basic Survey 1993, Basic Survey 2002, Basic Survey 2004, 2019 | `kiso2nd_bear5k`, `bear1993_10k`, `bear2002_10k`, `bear2004_5k`, `bear2019_5k` |
| National Sika Deer Distribution Mesh    | Basic Survey 1980, Basic Survey 2004                                             | `kiso2nd_deer5km`, `kiso6th_deer5km`                                           |

#### Coral Reef Ecosystem Surveys（3 datasets）

| Dataset                       | Details                                                                 | ID           |
| ----------------------------- | ----------------------------------------------------------------------- | ------------ |
| 4th Coral Survey（1988–1993） | Small-scale Ogasawara Coral Reef Area, Non-Coral Reef Distribution Area | `so4`, `sa4` |
| 5th Coral Survey（1993–1999） | Distribution Area                                                       | `sb5`        |

#### Seaweed Bed Surveys（2 datasets）

| Dataset                             | Details | ID       |
| ----------------------------------- | ------- | -------- |
| 4th Seaweed Bed Survey（1988–1993） |         | `mo4_v2` |
| 5th Seaweed Bed Survey（1993–1999） |         | `mo5_v5` |

## Requirements

- QGIS 3.44 or later

## License

- This plugin is licensed under the [GNU General Public License v2.0](LICENSE).
- The datasets loaded by this plugin are provided by MOE GeoPortal under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Credit the data as the [terms of use of the Biodiversity Center of Japan](https://www.biodic.go.jp/copyright/terms_of_service.html), which the license of every dataset refers to, ask: with the title, the provider and the URL of the page of the dataset, as in their example `出典：「タイトル」(提供元)(当該ページURL)`. The algorithm returns this credit line for the loaded dataset as its `ATTRIBUTION` output. If you edit or process the data, also state that and who did it.
- The vegetation map styles (`data_loader/styles/veg50000style.qml` and `veg2024style.qml`) are the [現存植生図1/50,000スタイル設定ファイル](https://geoportal.env.go.jp/content/0f214f1047444c158ec87d24be2d7224/about) and the [現存植生図2024スタイル設定ファイル](https://geoportal.env.go.jp/content/368329d069ab4e70a0b1938eb050ad07/about) published by the Biodiversity Center of Japan, Ministry of the Environment, used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The plugin converts their RasterFill symbols to native QGIS symbols when applying them.

## Authors

- [Keita Uemori](https://github.com/Geo-Jagaimo)
