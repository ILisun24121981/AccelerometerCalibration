import numpy as np
import pyqtgraph as pg
from PyQt6 import QtCore
from PyQt6.QtWidgets import QDialog, QRadioButton, QButtonGroup, QLabel, QLineEdit, QApplication
from acc_calibration.views.generated.ui_plot_view import Ui_PlotView


class PlotView(QDialog, Ui_PlotView):
    """Компонент представления (View) для интерактивного анализа сигналов акселерометра."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setupUi(self)

        pg.setConfigOptions(antialias=True)

        self.plot_widget = None
        self.raw_curve = None
        self.clean_curve = None
        self.peak_scatter = None
        self.legend = None
        self.filter_group = QButtonGroup(self)

        self.user_decision = "reject"
        self.on_filter_change_callback = None
        self.on_param_change_callback = None
        self.on_sampling_rate_change_callback = None

        self.param_widgets = {}
        self._current_lp = {}

        self.le_sr.textChanged.connect(self._on_qt_sr_changed)
        self.filter_group.buttonClicked.connect(self._on_qt_filter_changed)
        self.btn_accept.clicked.connect(self._on_qt_accept_clicked)
        self.btn_reject.clicked.connect(self._on_qt_reject_clicked)

    def display(
        self,
        t: np.ndarray,
        raw_data: np.ndarray,
        result_dict: dict,
        available_filters: list,
        full_config: dict,
        target_variable_name: str,
        search_mode: str,
        lang: str = "English",
    ) -> None:
        self.user_decision = "reject"

        loc_plot = {
            "Russian": {
                "window_title": f"Поиск {target_variable_name}",
                "raw_signal": "Сырой сигнал",
                "filtered_trend": "Отфильтрованный тренд",
                "max_label": "Максимум",
                "min_label": "Минимум",
                "filter_title": "Фильтр",
                "window_title_param": "Окно",
                "xlabel": "Время (сек)",
                "ylabel": "Ускорение",
                "data_length": "Длина данных (точек):",
                "sampling_rate": "Частота дискретизации (Гц):",
                "filter_select": "Выбор алгоритма фильтрации:",
                "btn_accept": "Принять результат",
                "btn_reject": "Отменить калибровку",
                "param_labels": {
                    "window_length": "Ширина окна",
                    "polyorder": "Порядок полинома",
                    "auto_window": "Авто-окно (0/1)",
                    "energy_threshold": "Порог энергии",
                    "mode": "Режим граничных условий",
                },
            },
            "English": {
                "window_title": f"Search {target_variable_name}",
                "raw_signal": "Raw signal",
                "filtered_trend": "Filtered trend",
                "max_label": "Maximum",
                "min_label": "Minimum",
                "filter_title": "Filter",
                "window_title_param": "Window",
                "xlabel": "Time (sec)",
                "ylabel": "Acceleration",
                "data_length": "Data length:",
                "sampling_rate": "Sampling rate (Hz):",
                "filter_select": "Select filtration algorithm:",
                "btn_accept": "Accept result",
                "btn_reject": "Cancel calibration",
                "param_labels": {
                    "window_length": "Window length",
                    "polyorder": "Polynomial order",
                    "auto_window": "Auto window (0/1)",
                    "energy_threshold": "Energy threshold",
                    "mode": "Boundary mode",
                },
            },
        }
        self._current_lp = loc_plot.get(lang, loc_plot["English"])
        self.setWindowTitle(self._current_lp["window_title"])
        self.lbl_data_length.setText(f"<b>{self._current_lp['data_length']}</b>")
        self.lbl_data_len_value.setText(str(len(raw_data)))
        self.lbl_sampling_rate.setText(self._current_lp["sampling_rate"])
        self.le_sr.setText(str(full_config.get("sampling_rate", 100.0)))
        self.lbl_filter_select.setText(self._current_lp["filter_select"])
        self.btn_accept.setText(self._current_lp["btn_accept"])
        self.btn_reject.setText(self._current_lp["btn_reject"])

        self._init_plot_widget(t, raw_data, result_dict, search_mode)
        self._populate_filter_radios(available_filters, result_dict["filter_name"])
        self.rebuild_parameter_inputs(result_dict["filter_name"], full_config)

        app = QApplication.instance()
        screen = app.primaryScreen().geometry() if app else None
        if screen:
            self.move((screen.width() - self.width()) // 2, (screen.height() - self.height()) // 2)

    def _init_plot_widget(self, t: np.ndarray, raw_data: np.ndarray, result_dict: dict, search_mode: str) -> None:
        if self.plot_widget is not None:
            self.plot_widget.clear()
            self.plot_widget.setParent(None)
            self.plot_widget.deleteLater()

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("w")
        self.plot_widget.getAxis("left").setPen("k")
        self.plot_widget.getAxis("bottom").setPen("k")
        self.plot_widget.getAxis("left").setTextPen("k")
        self.plot_widget.getAxis("bottom").setTextPen("k")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)

        self.legend = self.plot_widget.addLegend(offset=(10, 10))
        self.plot_vbox.addWidget(self.plot_widget)

        self.raw_curve = self.plot_widget.plot(
            t, raw_data, pen=pg.mkPen(color=(210, 210, 210), width=1), name=self._current_lp["raw_signal"]
        )
        self.clean_curve = self.plot_widget.plot(
            t, result_dict["clean_data"], pen=pg.mkPen(color="b", width=2), name=self._current_lp["filtered_trend"]
        )

        legend_label = self._current_lp["max_label"] if search_mode == "max" else self._current_lp["min_label"]
        self.peak_scatter = pg.ScatterPlotItem(
            size=12, brush=pg.mkBrush("r"), pen=pg.mkPen("r"), name=f"{legend_label}: {result_dict['max_value']:.2f}"
        )
        max_idx = result_dict["max_idx"]
        self.peak_scatter.setData(x=[t[max_idx]], y=[result_dict["max_value"]])
        self.plot_widget.addItem(self.peak_scatter)

        self.plot_widget.setLabel("bottom", self._current_lp["xlabel"])
        self.plot_widget.setLabel("left", self._current_lp["ylabel"])
        self._update_title_and_labels(result_dict)

    def _populate_filter_radios(self, available_filters: list, active_filter: str) -> None:
        for btn in self.filter_group.buttons():
            self.filter_group.removeButton(btn)
            btn.setParent(None)
            btn.deleteLater()

        for i, f_name in enumerate(available_filters):
            rb = QRadioButton(f_name)
            if f_name == active_filter:
                rb.setChecked(True)
            self.filter_group.addButton(rb, i)
            self.filters_vbox.addWidget(rb)
    def rebuild_parameter_inputs(self, filter_name: str, full_config: dict) -> None:
        """Безопасно перестраивает поля ввода параметров фильтра без утечек памяти."""
        self.params_container.blockSignals(True)

        for i in reversed(range(self.params_vbox.count())):
            widget = self.params_vbox.itemAt(i).widget()
            if widget:
                widget.blockSignals(True)
                widget.setParent(None)
                widget.deleteLater()
        self.param_widgets.clear()

        filter_params = full_config.get("filters", {}).get(filter_name, {})
        labels_map = self._current_lp.get("param_labels", {})

        for p_name, p_val in filter_params.items():
            if isinstance(p_val, (int, float, str)) and not isinstance(p_val, bool):
                display_name = labels_map.get(p_name, p_name)
                lbl = QLabel(f"{display_name}:")
                le = QLineEdit()

                le.blockSignals(True)
                le.setText(str(p_val))
                le.blockSignals(False)

                le.setProperty("param_name", p_name)
                le.textEdited.connect(self._handle_ui_param_edited)

                self.params_vbox.addWidget(lbl)
                self.params_vbox.addWidget(le)
                self.param_widgets[p_name] = le

        self.params_container.blockSignals(False)

    def _handle_ui_param_edited(self, text: str) -> None:
        sender = self.sender()
        if sender and self.on_param_change_callback:
            p_name = sender.property("param_name")
            if p_name:
                self.on_param_change_callback(p_name, text)

    def update_plot(self, t: np.ndarray, result_dict: dict) -> None:
        self.clean_curve.setData(t, result_dict["clean_data"])
        max_idx = result_dict["max_idx"]
        self.peak_scatter.setData(x=[t[max_idx]], y=[result_dict["max_value"]])
        self._update_title_and_labels(result_dict)

        legend_label = (
            self._current_lp["max_label"] if result_dict.get("search_mode", "max") == "max" else self._current_lp["min_label"]
        )
        for sample, label in self.legend.items:
            if sample is self.peak_scatter:
                label.setText(f"{legend_label}: {result_dict['max_value']:.2f}")
                break

    def _update_title_and_labels(self, result_dict: dict) -> None:
        title_text = (
            f"{self._current_lp['filter_title']}: {result_dict['filter_name']} | "
            f"{self._current_lp['window_title_param']}: {result_dict['window_length']}"
        )
        self.plot_widget.setTitle(f"<span style='font-size: 11pt; font-weight: bold;'>{title_text}</span>")

    def _on_qt_accept_clicked(self) -> None:
        self.user_decision = "accept"
        self.accept()

    def _on_qt_reject_clicked(self) -> None:
        self.user_decision = "reject"
        self.reject()

    def _on_qt_sr_changed(self, text: str) -> None:
        if self.on_sampling_rate_change_callback:
            self.on_sampling_rate_change_callback(text)

    def _on_qt_filter_changed(self, button) -> None:
        if self.on_filter_change_callback:
            self.on_filter_change_callback(button.text())

    def closeEvent(self, event) -> None:
        """Принудительно очищает и разрывает ВСЕ связи для гарантированной деаллокации ОЗУ."""
        self.raw_curve = None
        self.clean_curve = None
        self.peak_scatter = None
        self.legend = None

        self.on_filter_change_callback = None
        self.on_param_change_callback = None
        self.on_sampling_rate_change_callback = None

        if self.plot_widget:
            try:
                self.plot_widget.clear()
                self.plot_widget.setParent(None)
                self.plot_widget.deleteLater()
            except Exception:
                pass
            self.plot_widget = None

        super().closeEvent(event)
