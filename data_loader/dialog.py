"""
The algorithm dialog, which enables the prefecture only for the datasets
published per prefecture.
"""

# The dialog comes from the Processing plugin, not from the QGIS API, and QGIS
# 4.2 renamed it when it made the dialog dockable
try:
    from processing.gui.algorithm_widget import AlgorithmWidget as AlgorithmDialog
except ImportError:  # QGIS 3.44 to 4.0
    from processing.gui.AlgorithmDialog import AlgorithmDialog


def parameter_wrapper(dialog, name):
    """The widget wrapper of the parameter called name in the dialog."""
    panel = dialog.mainWidget()
    # QGIS 4.4 moved the parameters panel to C++, where wrappers() is a method
    # returning a list and wrapper() finds a wrapper by its parameter name
    if hasattr(panel, "wrapper"):
        return panel.wrapper(name)
    return panel.wrappers[name]  # QGIS 3.44 to 4.2


class MOELoaderDialog(AlgorithmDialog):
    def __init__(self, alg, parent=None):
        super().__init__(alg, parent=parent)
        self._dataset_mapping = alg._dataset_mapping
        self._dataset = parameter_wrapper(self, alg.CATEGORY)
        self._prefecture = parameter_wrapper(self, alg.PREFECTURE)

        self._dataset.widgetValueHasChanged.connect(self._update_prefecture)
        self._update_prefecture()

    def _update_prefecture(self):
        _, has_prefecture = self._dataset_mapping[self._dataset.parameterValue()]
        # The prefecture keeps its value while disabled, for when the user
        # selects such a dataset again; the algorithm ignores it meanwhile
        self._prefecture.wrappedWidget().setEnabled(has_prefecture)
        self._prefecture.wrappedLabel().setEnabled(has_prefecture)
