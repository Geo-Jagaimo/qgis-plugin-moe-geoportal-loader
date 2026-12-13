import contextlib
import os
import re
from urllib.parse import urlencode

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsFeature,
    QgsFeatureSink,
    QgsField,
    QgsFields,
    QgsProcessingAlgorithm,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingLayerPostProcessorInterface,
    QgsProcessingOutputFile,
    QgsProcessingOutputNumber,
    QgsProcessingOutputString,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterCrs,
    QgsProcessingParameterEnum,
    QgsProcessingParameterExtent,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterString,
    QgsProcessingUtils,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication

from .feature_downloader import FeatureDownloader, envelope
from .network import get_json
from .settings_datasets import DATASETS
from .settings_prefecture import PREFECTURE_NAMES_EN, PREFECTURES


# Read as xmin,xmax,ymin,ymax, in the CRS in brackets
EXTENT_EXAMPLE = "139.6,139.8,35.6,35.8 [EPSG:4326]"
# The コナラ－クリ群集 of the 1/50,000 vegetation maps
WHERE_EXAMPLE = "major1 = 7013"


def _dataset_list(per_prefecture_only=False):
    return ", ".join(
        f"{key} ({dataset['name']})"
        for key, dataset in DATASETS.items()
        if dataset["has_prefecture"] or not per_prefecture_only
    )


def _prefecture_list():
    return ", ".join(f"{code} ({name})" for code, name in PREFECTURES.items())


class _StylePostProcessor(QgsProcessingLayerPostProcessorInterface):
    _instance = None

    def __init__(self, qml_path):
        super().__init__()
        self.qml_path = qml_path
        _StylePostProcessor._instance = self

    def postProcessLayer(self, layer, context, feedback):
        if not self.qml_path or not os.path.exists(self.qml_path):
            return
        message, ok = layer.loadNamedStyle(self.qml_path)
        if ok:
            layer.triggerRepaint()
            feedback.pushInfo(f"Applied style to layer: {layer.name()}")
        else:
            feedback.pushWarning(f"Failed to apply style: {message}")


class MOELoaderAlgorithm(QgsProcessingAlgorithm):
    DATASET = "DATASET"
    CATEGORY = "CATEGORY"
    PREFECTURE = "PREFECTURE"
    PREFECTURE_CODE = "PREFECTURE_CODE"
    EXTENT = "EXTENT"
    WHERE = "WHERE"
    CRS = "CRS"
    ADD_AS_ARCGIS_LAYER = "ADD_AS_ARCGIS_LAYER"
    OUTPUT = "OUTPUT"
    STYLE = "STYLE"
    FEATURE_COUNT = "FEATURE_COUNT"
    SOURCE_URL = "SOURCE_URL"
    ATTRIBUTION = "ATTRIBUTION"

    def initAlgorithm(self, config=None):
        self._dataset_mapping = []
        dataset_options = []

        for dataset_key, dataset in DATASETS.items():
            self._dataset_mapping.append(
                (
                    dataset_key,
                    dataset["has_prefecture"],
                )
            )
            dataset_options.append(dataset["name"])

        # The help is the tooltip of each parameter in the dialog, and
        # processing.algorithmHelp() prints it for code and AI agents
        self._add_parameter(
            QgsProcessingParameterEnum(
                self.CATEGORY,
                self.tr("Dataset"),
                options=dataset_options,
                defaultValue=0,
            ),
            self.tr(
                "The position of the dataset in the list, from 0. New datasets "
                "are added at the end, so the positions do not change. To select "
                "the dataset by its ID, use DATASET."
            ),
        )

        self._add_parameter(
            QgsProcessingParameterString(
                self.DATASET, self.tr("Dataset ID"), optional=True
            ),
            self.tr(
                "Selects the dataset by its ID instead of its position in "
                "Dataset. The IDs are: {ids}"
            ).format(ids=_dataset_list()),
            advanced=True,
        )

        self._add_parameter(
            QgsProcessingParameterEnum(
                self.PREFECTURE,
                self.tr("Prefectures"),
                options=list(PREFECTURES.values()),
                optional=True,
                defaultValue=None,
            ),
            self.tr(
                "Required only for the datasets published per prefecture: "
                "{datasets}. The position of the prefecture in the list, from 0, "
                "not its JIS code: Tokyo is 12. To select the prefecture by its "
                "JIS code, use PREFECTURE_CODE."
            ).format(datasets=_dataset_list(per_prefecture_only=True)),
        )

        self._add_parameter(
            QgsProcessingParameterString(
                self.PREFECTURE_CODE, self.tr("Prefecture code (JIS)"), optional=True
            ),
            self.tr(
                "Selects the prefecture by its JIS code instead of its position "
                "in Prefectures: from 01 (Hokkaido) to 47 (Okinawa), and 13 for "
                "Tokyo."
            ),
            advanced=True,
        )

        self._add_parameter(
            QgsProcessingParameterExtent(
                self.EXTENT,
                self.tr("Extent to load"),
                optional=True,
                defaultValue=None,
            ),
            self.tr(
                "Only the features intersecting the extent are downloaded. As a "
                "string, give xmin,xmax,ymin,ymax [CRS] in this order, such as "
                "{example}. Without a CRS, the coordinates are taken to be in the "
                "CRS of the project."
            ).format(example=EXTENT_EXAMPLE),
        )

        self._add_parameter(
            QgsProcessingParameterString(
                self.WHERE, self.tr("Filter (WHERE clause)"), optional=True
            ),
            self.tr(
                "Only the features matching this condition are loaded, such as "
                "{example} for one vegetation type of the 1/50,000 vegetation "
                "maps. Write it as the WHERE clause of an ArcGIS query, not as a "
                "QGIS expression: give the fields by their names, as in the saved "
                "layers, not by the aliases of ArcGIS Feature Service layers, and "
                "put text in single quotes. With an extent, the features must "
                "match both. ArcGIS Feature Service layers keep it as their filter."
            ).format(example=WHERE_EXAMPLE),
        )

        self._add_parameter(
            QgsProcessingParameterCrs(
                self.CRS,
                self.tr("Output coordinate system"),
                optional=True,
                defaultValue=None,
            ),
            self.tr(
                "Reprojects the features when saving them. When empty, they keep "
                "the CRS of the service. Not used for ArcGIS Feature Service "
                "layers."
            ),
        )

        self._add_parameter(
            QgsProcessingParameterBoolean(
                self.ADD_AS_ARCGIS_LAYER,
                self.tr("Add as ArcGIS REST Server layer"),
                optional=True,
                defaultValue=False,
            ),
            self.tr(
                "Adds the data as an ArcGIS Feature Service layer instead of "
                "downloading the features. CRS is then not used."
            ),
        )

        self._add_parameter(
            # Unused for ArcGIS Feature Service layers, so optional;
            # createByDefault keeps a temporary layer as the default in the dialog
            QgsProcessingParameterFeatureSink(
                self.OUTPUT,
                self.tr("Output layer"),
                optional=True,
                createByDefault=True,
            ),
            self.tr(
                "Where to save the features. GeoPackage stores the style in the "
                "table, other formats in a QML file next to the output. Not "
                "needed when adding the data as an ArcGIS Feature Service layer."
            ),
        )

        # Callers such as processing.run() open OUTPUT without the style saved
        # with it: they apply this file themselves
        self.addOutput(QgsProcessingOutputFile(self.STYLE, self.tr("Style file")))
        self.addOutput(
            QgsProcessingOutputNumber(self.FEATURE_COUNT, self.tr("Number of features"))
        )
        self.addOutput(
            QgsProcessingOutputString(self.SOURCE_URL, self.tr("Source URL"))
        )
        self.addOutput(
            QgsProcessingOutputString(self.ATTRIBUTION, self.tr("Credit line"))
        )

    def _add_parameter(self, definition, help_text, advanced=False):
        definition.setHelp(help_text)
        if advanced:
            definition.setFlags(
                definition.flags() | Qgis.ProcessingParameterFlag.Advanced
            )
        self.addParameter(definition)

    def checkParameterValues(self, parameters, context):
        try:
            self._selection(parameters, context)
        except QgsProcessingException as e:
            return False, str(e)

        add_as_arcgis_layer = self.parameterAsBool(
            parameters, self.ADD_AS_ARCGIS_LAYER, context
        )
        if not add_as_arcgis_layer and not parameters.get(self.OUTPUT):
            return False, self.tr(
                "Please specify the save location for the output layer."
            )

        if parameters.get(self.EXTENT) not in (None, ""):
            extent = self.parameterAsExtent(parameters, self.EXTENT, context)
            # The service ignores an extent without area and returns every feature
            if not extent.isNull() and extent.isEmpty():
                return False, self.tr("The extent must have a width and a height.")

        return super().checkParameterValues(parameters, context)

    def createCustomParametersWidget(self, parent=None):
        # Imported only when needed: qgis_process, which also loads this
        # module, has no GUI
        try:
            from .dialog import MOELoaderDialog
        except ImportError:
            # The Processing plugin may rename its dialog again (see dialog.py):
            # QGIS then opens its own dialog, where the prefecture is always enabled
            return None
        return MOELoaderDialog(self, parent=parent)

    def _selection(self, parameters, context):
        """The key of the dataset to load and the JIS code of its prefecture,
        None for the datasets not published per prefecture."""
        dataset_key = self.parameterAsString(parameters, self.DATASET, context).strip()
        if not dataset_key:
            dataset_idx = self.parameterAsEnum(parameters, self.CATEGORY, context)
            dataset_key, _ = self._dataset_mapping[dataset_idx]
        elif dataset_key not in DATASETS:
            raise QgsProcessingException(
                self.tr("Unknown dataset ID: {value}. The IDs are: {ids}").format(
                    value=dataset_key, ids=_dataset_list()
                )
            )

        if not DATASETS[dataset_key]["has_prefecture"]:
            return dataset_key, None

        value = self.parameterAsString(parameters, self.PREFECTURE_CODE, context)
        value = value.strip()
        if value:
            pref_code = value.zfill(2)
            if pref_code not in PREFECTURES:
                raise QgsProcessingException(
                    self.tr(
                        "Unknown prefecture code: {value}. The JIS codes are: {codes}"
                    ).format(value=value, codes=_prefecture_list())
                )
            return dataset_key, pref_code

        if parameters.get(self.PREFECTURE) in (None, ""):
            raise QgsProcessingException(self.tr("Please select a prefecture."))
        pref_idx = self.parameterAsEnum(parameters, self.PREFECTURE, context)
        return dataset_key, list(PREFECTURES)[pref_idx]

    def processAlgorithm(self, parameters, context, feedback):
        dataset_key, pref_code = self._selection(parameters, context)
        dataset = DATASETS[dataset_key]
        url = dataset["url"]

        has_prefecture = pref_code is not None
        pref_idx = None
        if has_prefecture:
            pref_idx = list(PREFECTURES).index(pref_code)
            url = url.format(
                pref_code=pref_code, pref_name=PREFECTURE_NAMES_EN[pref_code]
            )

        feedback.pushInfo(f"Loading from: {url}")

        add_as_arcgis_layer = self.parameterAsBool(
            parameters, self.ADD_AS_ARCGIS_LAYER, context
        )

        if add_as_arcgis_layer:
            results = self._load_as_arcgis_layer(
                url,
                dataset,
                has_prefecture,
                pref_idx,
                parameters,
                context,
                feedback,
            )
        else:
            if not parameters.get(self.OUTPUT):
                raise QgsProcessingException(
                    self.tr("Please specify the save location for the output layer.")
                )
            results = self._save_to_file(
                url,
                parameters,
                context,
                feedback,
                dataset=dataset,
                dataset_key=dataset_key,
                has_prefecture=has_prefecture,
                pref_idx=pref_idx,
            )

        results[self.ATTRIBUTION] = self._attribution(dataset, pref_idx)
        return results

    def _attribution(self, dataset, pref_idx):
        """The credit line, as the terms of use of the Biodiversity Center,
        which the license of every dataset refers to, ask for it."""
        title = dataset["title"]
        if pref_idx is None:
            item_id = dataset["item_id"]
        else:
            pref_code = list(PREFECTURES)[pref_idx]
            item_id = dataset["item_ids"][pref_code]
            title = title.format(pref_code=pref_code, prefecture=PREFECTURES[pref_code])
        return self.tr('Source: "{title}" ({credit}) ({url}), CC BY 4.0').format(
            title=title,
            credit=dataset["credit"],
            url=f"https://geoportal.env.go.jp/datasets/{item_id}/about",
        )

    def _fetch_json(self, url, feedback, error_context):
        try:
            # Qt can also open file:// URLs, so only allow HTTP(S)
            if not url.startswith(("https://", "http://")):
                raise ValueError(f"Unsupported URL scheme: {url}")
            data = get_json(url, feedback)
        except (OSError, ValueError) as e:
            raise QgsProcessingException(f"{error_context}: {e}") from e

        # ArcGIS reports errors such as "499 Token Required" in the JSON body
        error = data.get("error") if isinstance(data, dict) else None
        if error:
            raise QgsProcessingException(
                f"{error_context}: {error.get('code')} {error.get('message')}"
            )
        return data

    def _resolve_layer_url_and_meta(self, url, feedback):
        service_meta = self._fetch_json(
            f"{url}?f=json", feedback, "Failed to fetch FeatureServer metadata"
        )
        layers = service_meta.get("layers", [])
        if not layers:
            raise QgsProcessingException(f"No layers found in FeatureServer: {url}")

        first_layer = layers[0]
        layer_id = first_layer.get("id")
        layer_url = f"{url}/{layer_id}"

        try:
            layer_meta = self._fetch_json(
                f"{layer_url}?f=json", feedback, "Failed to fetch layer metadata"
            )
        except QgsProcessingException as e:
            # Only used for the CRS and page size; the layer itself still loads
            feedback.pushWarning(str(e))
            layer_meta = {}

        return (layer_url, service_meta, layer_meta)

    def _build_layer_name(self, dataset, has_prefecture, pref_idx):
        layer_name = dataset["name"].replace("- 都道府県別", "").strip()
        if has_prefecture and pref_idx is not None:
            prefecture_name = list(PREFECTURES.values())[pref_idx]
            layer_name = f"{prefecture_name}_{layer_name}"
        return layer_name

    def _create_arcgis_vector_layer(
        self, layer_url, layer_name, feedback, extent=None, where=None
    ):
        uri = f"url='{layer_url}'"
        if extent is not None:
            # QGIS then requests only the features whose bounding box
            # intersects the extent, which must be in the CRS of the service
            uri += f" bbox='{envelope(extent)}'"
        if where is not None:
            # QGIS sends it to the service with every query, and shows it as the
            # filter of the layer. The rest of the URI is the clause, unquoted,
            # so it comes last.
            uri += f" sql={where}"
        vector_layer = QgsVectorLayer(uri, layer_name, "arcgisfeatureserver")
        if not vector_layer.isValid():
            raise QgsProcessingException(f"Failed to load layer (URL: {layer_url})")
        return vector_layer

    def _open_feature_stream(
        self, layer_url, vector_layer, layer_meta, feedback, extent=None, where=None
    ):
        # Much faster than vector_layer.getFeatures(), which fetches 100 at a time
        return FeatureDownloader(
            layer_url,
            vector_layer.fields(),
            vector_layer.wkbType(),
            feedback,
            page_size=layer_meta.get("maxRecordCount"),
            extent=extent,
            where=where,
        )

    def _service_crs(self, service_meta, layer_meta, feedback):
        """The CRS the service data is in, invalid when unknown."""
        extent_ref = (layer_meta.get("extent") or {}).get("spatialReference")
        layer_ref = layer_meta.get("spatialReference")
        service_ref = service_meta.get("spatialReference", {})
        spatial_ref = extent_ref or layer_ref or service_ref

        esri_crs = self._crs_from_esri_spatial_ref(spatial_ref, feedback)
        if esri_crs and esri_crs.isValid():
            return esri_crs
        return QgsCoordinateReferenceSystem()

    def _set_vector_layer_crs(self, vector_layer, service_crs, feedback):
        # Only the CRS the service data is in: setCrs() relabels coordinates
        # without reprojecting them, so the user-specified CRS must not go here.
        if service_crs.isValid():
            feedback.pushInfo(f"Using ESRI-defined CRS: {service_crs.authid()}")
        else:
            feedback.pushInfo(
                f"No valid CRS found, using layer default: {vector_layer.crs().authid()}"
            )
            return

        vector_layer.setCrs(service_crs)

    def _download_extent(self, parameters, context, service_crs, feedback):
        """The extent to load in the CRS of the service, or None to load everything."""
        extent = self.parameterAsExtent(parameters, self.EXTENT, context)
        if extent.isNull():
            return None

        extent_crs = self.parameterAsExtentCrs(parameters, self.EXTENT, context)
        if extent_crs.isValid() and extent_crs != service_crs:
            if not service_crs.isValid():
                raise QgsProcessingException(
                    "Cannot use the extent: the source CRS is unknown."
                )
            transform = QgsCoordinateTransform(
                extent_crs, service_crs, context.transformContext()
            )
            # Like QGIS for extents: a bounding box needs no accurate transformation
            transform.setBallparkTransformsAreAppropriate(True)
            try:
                extent = transform.transformBoundingBox(extent)
            except QgsCsException as e:
                raise QgsProcessingException(
                    f"Cannot transform the extent to {service_crs.authid()}: {e}"
                ) from e

        feedback.pushInfo(
            f"Loading the features intersecting the extent: {extent.toString(-1)}"
            f" ({service_crs.authid() or 'source CRS'})"
        )
        return extent

    def _where(self, parameters, context):
        """The WHERE clause the features to load must match, None to load them all."""
        return self.parameterAsString(parameters, self.WHERE, context).strip() or None

    def _check_where(self, layer_url, where, feedback):
        """Has the service check the clause before the layer is opened: QGIS
        would open it as invalid, or from QGIS 4.4 on as valid but without
        features, and the download would retry it in vain."""
        if where is None:
            return
        query = urlencode({"where": where, "returnCountOnly": "true", "f": "json"})
        # The service explains a mistake, such as a field that does not exist
        data = self._fetch_json(
            f"{layer_url}/query?{query}",
            feedback,
            f"Failed to check the filter {where!r}",
        )
        feedback.pushInfo(f"{data.get('count')} features match the filter: {where}")

    def _warn_if_empty(self, count, extent, where, feedback):
        if count:
            return
        if extent is not None and where is not None:
            feedback.pushWarning("No features in the extent match the filter.")
        elif extent is not None:
            feedback.pushWarning("No features intersect the extent.")
        elif where is not None:
            feedback.pushWarning("No features match the filter.")

    def _extract_output_path(self, dest_id):
        dest_str = dest_id or ""
        output_path = dest_str.split("|", 1)[0] if "|" in dest_str else dest_str

        if output_path and output_path.startswith("ogr:"):
            m = re.search(r"dbname='?([^' ]+)'?", output_path)
            if m:
                output_path = m.group(1)

        return output_path

    def _load_as_arcgis_layer(
        self, url, dataset, has_prefecture, pref_idx, parameters, context, feedback
    ):
        layer_url, service_meta, layer_meta = self._resolve_layer_url_and_meta(
            url, feedback
        )
        service_crs = self._service_crs(service_meta, layer_meta, feedback)
        extent = self._download_extent(parameters, context, service_crs, feedback)
        where = self._where(parameters, context)
        self._check_where(layer_url, where, feedback)
        layer_name = self._build_layer_name(dataset, has_prefecture, pref_idx)
        vector_layer = self._create_arcgis_vector_layer(
            layer_url, layer_name, feedback, extent=extent, where=where
        )

        self._set_vector_layer_crs(vector_layer, service_crs, feedback)
        self._warn_if_empty(vector_layer.featureCount(), extent, where, feedback)

        param_crs = self.parameterAsCrs(parameters, self.CRS, context)
        if param_crs.isValid() and param_crs != vector_layer.crs():
            feedback.pushWarning(
                f"Output CRS {param_crs.authid()} is not applied to ArcGIS "
                "layers; QGIS reprojects them on the fly."
            )

        # processAlgorithm runs in a background thread, so hand the layer to
        # QGIS, which adds it to the project on the main thread afterwards
        context.temporaryLayerStore().addMapLayer(vector_layer)
        context.addLayerToLoadOnCompletion(
            vector_layer.id(),
            QgsProcessingContext.LayerDetails(
                layer_name, context.project(), self.OUTPUT
            ),
        )
        feedback.pushInfo(f"Successfully loaded layer: {layer_name}")
        # The layer has the style of the service: no STYLE
        return {
            self.OUTPUT: vector_layer.id(),
            self.FEATURE_COUNT: vector_layer.featureCount(),
            self.SOURCE_URL: layer_url,
        }

    def _save_to_file(
        self,
        url,
        parameters,
        context,
        feedback,
        dataset=None,
        dataset_key=None,
        has_prefecture=False,
        pref_idx=None,
    ):
        layer_url, service_meta, layer_meta = self._resolve_layer_url_and_meta(
            url, feedback
        )
        service_crs = self._service_crs(service_meta, layer_meta, feedback)
        extent = self._download_extent(parameters, context, service_crs, feedback)
        where = self._where(parameters, context)
        self._check_where(layer_url, where, feedback)
        # QGIS requests the IDs of all the features when it opens the layer:
        # limit that to the extent and the filter as well
        vector_layer = self._create_arcgis_vector_layer(
            layer_url, "temp", feedback, extent=extent, where=where
        )

        self._set_vector_layer_crs(vector_layer, service_crs, feedback)

        source_crs = vector_layer.crs()
        param_crs = self.parameterAsCrs(parameters, self.CRS, context)
        if param_crs.isValid() and param_crs != source_crs:
            if not source_crs.isValid():
                raise QgsProcessingException(
                    "Cannot reproject to the output CRS: the source CRS is unknown."
                )
            final_output_crs = param_crs
            feedback.pushInfo(
                f"Reprojecting on save: {source_crs.authid()} → {final_output_crs.authid()}"
            )
            transform = QgsCoordinateTransform(
                source_crs, final_output_crs, context.transformContext()
            )
        else:
            final_output_crs = source_crs
            transform = None

        cleaned_fields = QgsFields()
        for field in vector_layer.fields():
            new_field = QgsField(field)
            new_field.setAlias("")
            new_field.setComment("")
            cleaned_fields.append(new_field)

        (sink, dest_id) = self.parameterAsSink(
            parameters,
            self.OUTPUT,
            context,
            cleaned_fields,
            vector_layer.wkbType(),
            final_output_crs,
        )

        if sink is None:
            raise QgsProcessingException(self.tr("Failed to create output layer."))

        feedback.pushInfo(
            f"Output CRS: {final_output_crs.authid() if final_output_crs.isValid() else 'Unknown'}"
        )

        features = self._open_feature_stream(
            layer_url, vector_layer, layer_meta, feedback, extent=extent, where=where
        )
        total = len(features)
        self._warn_if_empty(total, extent, where, feedback)
        feedback.pushInfo(f"Writing {total} features to output...")

        processed = 0
        for feature in features:
            if feedback.isCanceled():
                break
            new_f = QgsFeature(feature)
            if transform and new_f.hasGeometry():
                try:
                    geom = new_f.geometry()
                    if not geom.isEmpty():
                        geom.transform(transform)
                        new_f.setGeometry(geom)
                except Exception as e:
                    feedback.pushWarning(
                        f"Skipping feature due to transform error: {str(e)}"
                    )
                    continue
            sink.addFeature(new_f, QgsFeatureSink.Flag.FastInsert)
            processed += 1
            if total > 0:
                feedback.setProgress(int((processed / total) * 100))

        feedback.pushInfo(f"Successfully wrote {processed} features")

        del sink

        output_path = self._extract_output_path(dest_id)
        is_file_output = bool(output_path) and os.path.isabs(output_path)

        # QGIS registers the output when "Open output file after running
        # algorithm" is checked and loads it on the main thread afterwards
        will_load = context.willLoadLayerOnCompletion(dest_id)

        layer_name = self._build_layer_name(dataset, has_prefecture, pref_idx)
        # A .qml next to the output belongs to the whole file, so the tables of
        # one GeoPackage would overwrite each other's style: when the format
        # can, store the style in the table itself
        output_layer = (
            self._open_style_storing_output(dest_id) if is_file_output else None
        )
        next_to_output = is_file_output and output_layer is None
        qml_path = self._save_style_qml(
            vector_layer, output_path, dataset_key, next_to_output, feedback
        )
        if qml_path and output_layer is not None:
            self._save_style_in_output(output_layer, qml_path, layer_name, feedback)

        if will_load:
            details = context.layerToLoadOnCompletionDetails(dest_id)
            details.name = layer_name
            if qml_path:
                details.setPostProcessor(_StylePostProcessor(qml_path))
        return {
            self.OUTPUT: dest_id,
            self.STYLE: qml_path,
            self.FEATURE_COUNT: processed,
            self.SOURCE_URL: layer_url,
        }

    def _open_style_storing_output(self, dest_id):
        """The output layer if its format can store styles, as GeoPackage can."""
        options = QgsVectorLayer.LayerOptions()
        options.loadDefaultStyle = False
        output_layer = QgsVectorLayer(dest_id, "output", "ogr", options)
        if output_layer.isValid() and (
            output_layer.dataProvider().styleStorageCapabilities()
            & Qgis.ProviderStyleStorageCapability.SaveToDatabase
        ):
            return output_layer
        return None

    def _save_style_in_output(self, output_layer, qml_path, style_name, feedback):
        message, ok = output_layer.loadNamedStyle(qml_path)
        if ok:
            # Stored as the table's default style, which QGIS applies when opening it
            if hasattr(output_layer, "saveStyleToDatabaseV2"):
                _, message = output_layer.saveStyleToDatabaseV2(
                    style_name, "", True, ""
                )
            else:  # QGIS 3.44.0
                message = output_layer.saveStyleToDatabase(style_name, "", True, "")
            ok = not message

        if ok:
            feedback.pushInfo(f"Saved style in the output: {output_layer.source()}")
        else:
            feedback.reportError(
                f"Failed to save style in {output_layer.source()}: {message}"
            )

    def _save_style_qml(
        self, vector_layer, output_path, dataset_key, next_to_output, feedback
    ):
        if next_to_output:
            base, _ = os.path.splitext(output_path)
            qml_path = base + ".qml"
        else:
            # Returned as STYLE, so kept: QGIS removes its Processing temporary
            # folder when it exits
            qml_path = QgsProcessingUtils.generateTempFilename(f"{dataset_key}.qml")

        # Use bundled QML if available
        bundled_qml = self._get_bundled_qml(dataset_key)
        if bundled_qml:
            import shutil

            shutil.copy2(bundled_qml, qml_path)
            feedback.pushInfo(f"Using bundled style: {bundled_qml}")
            from .style_converter import convert_rasterfill_qml

            if convert_rasterfill_qml(qml_path):
                feedback.pushInfo("Converted RasterFill to native symbols")
            return qml_path

        message, ok = vector_layer.saveNamedStyle(qml_path)
        if ok:
            feedback.pushInfo(f"Saved style file: {qml_path}")
            return qml_path

        feedback.reportError(f"Failed to save style to {qml_path}: {message}")
        if not next_to_output:
            with contextlib.suppress(OSError):
                os.remove(qml_path)
        return None

    def _get_bundled_qml(self, dataset_key):
        # The official style files keep their published names, so several
        # datasets can share one, like the eight blocks of the 2024 map
        style = DATASETS.get(dataset_key, {}).get("style")
        if not style:
            return None
        qml_path = os.path.join(os.path.dirname(__file__), "styles", style)
        if os.path.exists(qml_path):
            return qml_path
        return None

    def _crs_from_esri_spatial_ref(self, spatial_ref, feedback):
        if not spatial_ref:
            return None

        wkid = spatial_ref.get("latestWkid") or spatial_ref.get("wkid")
        if wkid is not None:
            esri_to_epsg = {
                102100: 3857,
                102113: 3857,
            }
            wkid = esri_to_epsg.get(wkid, wkid)

            if wkid is not None:
                try:
                    wkid_int = int(wkid)
                    crs = QgsCoordinateReferenceSystem.fromEpsgId(wkid_int)
                    if crs.isValid():
                        return crs
                except (ValueError, TypeError) as e:
                    feedback.reportError(f"Invalid WKID format: {wkid} - {str(e)}")

        wkt = spatial_ref.get("wkt") or spatial_ref.get("latestWkt")
        if wkt:
            crs = QgsCoordinateReferenceSystem()
            if crs.createFromWkt(wkt):
                return crs

        return None

    def shortHelpString(self):
        paragraphs = [
            self.tr(
                "Vegetation, mammal, bear, coral and seagrass maps of Japan, "
                'downloaded from <a href="https://geoportal.env.go.jp/">MOE GeoPortal</a>, '
                "the geospatial information portal site of the Ministry of the "
                "Environment (CC BY 4.0)."
            ),
            self.tr(
                "Datasets: the 1/50,000 vegetation maps by prefecture, the 2024 "
                "vegetation maps by block, the vegetation overview map of the "
                "Northern Territories, the distribution maps of badgers, foxes "
                "and raccoon dogs, the national distribution meshes of bears and "
                "sika deer, the coral maps of the 4th and 5th surveys and the "
                "seagrass and seaweed bed maps of the 4th and 5th surveys."
            ),
            self.tr(
                "The features are saved to the output with their style. If you "
                "specify an extent to load, such as a rectangle drawn on the map "
                "canvas or the extent of a layer, only the features intersecting "
                "it are downloaded. If necessary, the data can be added as an "
                "ArcGIS Feature Service layer instead."
            ),
            self.tr(
                "To load only some of the features, write a condition on their "
                "attributes as the filter, such as {example}. The service "
                "selects them, so a filter on a large dataset also saves time."
            ).format(example=WHERE_EXAMPLE),
            self.tr(
                "The style is also saved as a QML file and returned as STYLE. "
                "When you load OUTPUT yourself, as after processing.run(), "
                "apply it with layer.loadNamedStyle(STYLE)."
            ),
            self.tr(
                "From Python, select the dataset by its ID with DATASET and the "
                "prefecture by its JIS code with PREFECTURE_CODE, as "
                '{"DATASET": "vg_50000", "PREFECTURE_CODE": "13"} for the '
                "1/50,000 vegetation map of Tokyo: CATEGORY and PREFECTURE take "
                "positions in their lists."
            ),
            self.tr(
                "FEATURE_COUNT is the number of features, SOURCE_URL the URL of "
                "the layer of the service and ATTRIBUTION the credit line to show "
                "with the data. If you edit or process the data, also state that "
                "and who did it, as the terms of use require."
            ),
        ]
        return "\n".join(paragraphs)

    def name(self):
        return "moe_geoportal_loader"

    def displayName(self):
        return self.tr(
            "Load MOE GeoPortal data (vegetation, mammals, corals, seagrass beds)"
        )

    def group(self):
        return None

    def groupId(self):
        return None

    def tr(self, string):
        return QCoreApplication.translate("MOELoaderAlgorithm", string)

    def createInstance(self):
        return MOELoaderAlgorithm()
