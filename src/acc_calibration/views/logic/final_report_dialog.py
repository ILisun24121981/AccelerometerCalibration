from datetime import datetime
from typing import Dict, Any, Tuple
from PyQt6 import QtCore
from PyQt6.QtWidgets import QDialog, QApplication
from acc_calibration.views.generated.ui_final_report_dialog import Ui_FinalReportDialog
from acc_calibration.views.templates import render_final_report


class FinalReportDialog(QDialog, Ui_FinalReportDialog):
    """Финальное окно результатов калибровки с динамическим пересчетом коэффициентов."""

    def __init__(self, lang: str = "English", parent=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setupUi(self)

        self.lang = lang
        self.confirmed_norm_value = 1000.0
        self._calib_results: Dict[str, Any] = {}

        self.loc = {
            "Russian": {
                "title": "Результаты калибровки",
                "label": "Расчет калибровочных коэффициентов успешно завершен",
                "header": "📊 ИТОГОВЫЕ РЕЗУЛЬТАТЫ РАСЧЕТА КАЛИБРОВКИ:",
                "offset": "📍 ВЕКТОР СМЕЩЕНИЯ НУЛЯ (OFFSET):",
                "ranges": "📍 ДИАПАЗОН ШКАЛЫ (SCALE RANGES):",
                "time": "🕒 Время расчета:",
                "norm_lbl": "Значение нормы (NORM):",
                "btn_finish": "Завершить калибровку",
                "btn_continue": "Продолжить сбор данных",
            },
            "English": {
                "title": "Calibration Results",
                "label": "Calculation of calibration coefficients successfully completed",
                "header": "📊 FINAL CALIBRATION CALCULATION RESULTS:",
                "offset": "📍 OFFSET VECTOR:",
                "ranges": "📍 SCALE RANGES:",
                "time": "🕒 Calculation time:",
                "norm_lbl": "Norm Value:",
                "btn_finish": "Finish Calibration",
                "btn_continue": "Continue data collection",
            },
        }
        self.lp = self.loc.get(self.lang, self.loc["English"])

        self.setWindowTitle(self.lp["title"])
        self.lbl_header.setText(f"<b>{self.lp['label']}</b>")
        self.lbl_norm.setText(f"<b>{self.lp['norm_lbl']}</b>")
        self.btn_finish.setText(self.lp["btn_finish"])
        self.btn_continue.setText(self.lp["btn_continue"])

        self.norm_input.textChanged.connect(self._update_report_html)
        self.btn_finish.clicked.connect(self.accept)
        self.btn_continue.clicked.connect(self.reject)

    def display(
        self,
        calib_results: Dict[str, Any],
        filter_info: Dict[str, str],
        default_norm: float = 1000.0,
    ) -> Tuple[bool, float]:
        self._calib_results = calib_results
        self.confirmed_norm_value = default_norm
        self.norm_input.setText(str(default_norm))
        self._update_report_html()

        app = QApplication.instance()
        screen = app.primaryScreen().geometry() if app else None
        if screen:
            self.move((screen.width() - self.width()) // 2, (screen.height() - self.height()) // 2)

        if self.exec() == QDialog.DialogCode.Accepted:
            return True, self.confirmed_norm_value
        return False, self.confirmed_norm_value

    def _update_report_html(self) -> None:
        if not self._calib_results:
            return
        try:
            self.confirmed_norm_value = float(self.norm_input.text())
        except ValueError:
            self.confirmed_norm_value = 0.0

        ranges = self._calib_results["scale_ranges"]
        scale_factors = {
            axis: (self.confirmed_norm_value / ranges[axis] if ranges[axis] != 0 else 0.0)
            for axis in ("X", "Y", "Z")
        }
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        html = render_final_report(
            offsets=self._calib_results["offsets"],
            scale_ranges=ranges,
            scale_factors=scale_factors,
            timestamp=timestamp,
            lp=self.lp,
        )
        self.text_widget.setHtml(html)
