import os
import sys
import subprocess
from typing import Optional, Dict, Any
from PyQt6 import QtCore
from PyQt6.QtWidgets import QDialog, QApplication
from acc_calibration.views.generated.ui_intermediate_dialog import Ui_IntermediateDialog
from acc_calibration.views.templates import render_intermediate_matrix, render_intermediate_log


class IntermediateDialog(QDialog, Ui_IntermediateDialog):
    """Окно отображения промежуточных результатов в виде матрицы 2х3."""

    def __init__(self, lang: str = "English", parent=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setupUi(self)

        self.lang = lang
        self.user_decision = "continue"
        self.on_reset_callback = None
        self.is_closed_by_x = True

        self._abs_path = ""
        self._current_target_stored: Optional[str] = None
        self._is_current_stored = False

        self.loc = {
            "Russian": {
                "start_title": "Промежуточные результаты",
                "start_label": "Загружено из файла:",
                "current_title": "Текущий промежуточный результат",
                "current_label": "Загружено в файл:",
                "btn_continue": "Продолжить сбор данных",
                "btn_finish": "Start Calibration",
                "btn_reset_all": "Сбросить все",
                "btn_reset_curr": "Сбросить текущий",
                "btn_change_file": "Сменить файл калибровки",
                "device_lbl": "Номер прибора:",
                "text_completed": "Все значения для выполнения калибровки собраны.",
                "matrix_missing": "  • значения не определены\n",
                "matrix_loaded": "  • загруженные значения\n",
                "matrix_current": "  • текущее принятое значение\n",
                "report_val": "  • Значение экстремума:",
                "report_time": "  • Время:",
            },
            "English": {
                "start_title": "Intermediate Results",
                "start_label": "Loaded from file:",
                "current_title": "Current Intermediate Result",
                "current_label": "Saved to file:",
                "btn_continue": "Continue data collection",
                "btn_finish": "Start Calibration",
                "btn_reset_all": "Reset all",
                "btn_reset_curr": "Reset current",
                "btn_change_file": "Change Calibration File",
                "device_lbl": "Device Number:",
                "text_completed": "All values for calibration have been collected.",
                "matrix_missing": "  • values are not defined\n",
                "matrix_loaded": "  • loaded values\n",
                "matrix_current": "  • current accepted value\n",
                "report_val": "  • Extreme value:",
                "report_time": "  • Fixation timestamp:",
            },
        }
        self.lp = self.loc.get(self.lang, self.loc["English"])

        self.lbl_link.linkActivated.connect(self._open_folder_containing_file)
        self.btn_change_file.clicked.connect(self._on_change_file_clicked)
        self.btn_reset.clicked.connect(self._trigger_reset_action)
        self.btn_continue.clicked.connect(self._on_continue_clicked)
        self.btn_finish.clicked.connect(self._on_finish_clicked)

    def display(
        self,
        axes_values: Dict[str, Optional[float]],
        all_results_meta: Dict[str, Any],
        result_path: str,
        device_number: str,
        current_target: Optional[str] = None,
        is_current_session: bool = False,
    ) -> str:
        self._abs_path = os.path.abspath(result_path)
        self._current_target_stored = current_target
        self._is_current_stored = is_current_session

        self.setWindowTitle(self.lp["current_title"] if is_current_session else self.lp["start_title"])
        self.lbl_device.setText(f"<h2>{self.lp['device_lbl']} <span style='color: #1A237E;'>{device_number}</span></h2>")

        prefix = self.lp["current_label"] if is_current_session else self.lp["start_label"]
        self.lbl_link.setText(f"<b>{prefix}</b> <a href='#'>{os.path.basename(self._abs_path)}</a>")

        self.btn_change_file.setText(self.lp["btn_change_file"])
        self.btn_change_file.setVisible(not is_current_session)

        self.lbl_completed.setText(f"<b>{self.lp['text_completed']}</b>")
        self.btn_reset.setText(self.lp["btn_reset_curr"] if is_current_session else self.lp["btn_reset_all"])
        self.btn_continue.setText(self.lp["btn_continue"])
        self.btn_finish.setText(self.lp["btn_finish"])

        self.refresh_ui_content(axes_values, all_results_meta)

        app = QApplication.instance()
        screen = app.primaryScreen().geometry() if app else None
        if screen:
            self.move((screen.width() - self.width()) // 2, (screen.height() - self.height()) // 2)

        self.exec()
        return self.user_decision

    def refresh_ui_content(self, axes_values: Dict[str, Optional[float]], all_results_meta: Dict[str, Any]) -> None:
        self.matrix_box.setHtml(
            render_intermediate_matrix(axes_values, self._current_target_stored, self._is_current_stored, self.lp)
        )
        self.text_widget.setText(render_intermediate_log(all_results_meta, self.lp))

        is_fully_completed = all(
            axes_values.get(f) is not None for f in ("Xmax", "Xmin", "Ymax", "Ymin", "Zmax", "Zmin")
        )
        self.btn_finish.setVisible(is_fully_completed)
        self.lbl_completed.setVisible(is_fully_completed)

    def _open_folder_containing_file(self) -> None:
        folder_path = os.path.dirname(self._abs_path)
        if os.path.exists(folder_path):
            if sys.platform == "win32":
                os.startfile(folder_path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder_path])
            else:
                subprocess.Popen(["xdg-open", folder_path])

    def _on_change_file_clicked(self) -> None:
        self.is_closed_by_x = False
        self.user_decision = "change_file"
        self.accept()

    def _on_continue_clicked(self) -> None:
        self.is_closed_by_x = False
        self.user_decision = "continue"
        self.accept()

    def _on_finish_clicked(self) -> None:
        self.is_closed_by_x = False
        self.user_decision = "finish"
        self.accept()

    def _trigger_reset_action(self) -> None:
        if self.on_reset_callback:
            self.on_reset_callback()
