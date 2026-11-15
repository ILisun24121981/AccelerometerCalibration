import os
import sys
import subprocess
from pathlib import Path
from PyQt6.QtWidgets import QDialog
from acc_calibration.views.generated.ui_calibration_override_dialog import Ui_CalibrationOverrideDialog


class CalibrationOverrideDialog(QDialog, Ui_CalibrationOverrideDialog):
    """Предупреждающее окно при попытке перезаписать готовую калибровку акселерометра."""

    def __init__(self, device_number: str, result_path: Path, lang: str = "English", parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.is_closed_by_x = True
        self._abs_path = result_path.resolve()

        self.loc = {
            "Russian": {
                "title": "Предупреждение",
                "device_lbl": "Номер прибора:",
                "msg": "<br><b>В данной сессии калибровок уже выполнена калибровка акселерометра.<br><br>"
                       "Повторный запуск процесса приведет к необходимости повторно произвести "
                       "все калибровки, относящиеся к акселерометру.</b>",
                "btn_ok": "ОК",
                "btn_cancel": "Сменить файл калибровки",
            },
            "English": {
                "title": "Warning",
                "device_lbl": "Device Number:",
                "msg": "<br><b>Accelerometer calibration has already been completed in this session.<br><br>"
                       "Restarting the process will require repeating all calibrations "
                       "related to the accelerometer.</b>",
                "btn_ok": "OK",
                "btn_cancel": "Change Calibration File",
            },
        }
        lp = self.loc.get(lang, self.loc["English"])

        self.setWindowTitle(lp["title"])
        self.lbl_device.setText(f"<h2>{lp['device_lbl']} <span style='color: #1A237E;'>{device_number}</span></h2>")
        self.lbl_link.setText(f"<center><a href='#'>{self._abs_path.name}</a></center>")
        self.lbl_msg.setText(lp["msg"])
        self.btn_ok.setText(lp["btn_ok"])
        self.btn_cancel.setText(lp["btn_cancel"])

        self.lbl_link.linkActivated.connect(self._open_folder)
        self.btn_ok.clicked.connect(self._handle_ok_click)
        self.btn_cancel.clicked.connect(self._handle_change_click)

    def _open_folder(self) -> None:
        folder_path = self._abs_path.parent
        if folder_path.exists():
            if sys.platform == "win32":
                os.startfile(folder_path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder_path])
            else:
                subprocess.Popen(["xdg-open", folder_path])

    def _handle_ok_click(self) -> None:
        self.is_closed_by_x = False
        self.accept()

    def _handle_change_click(self) -> None:
        self.is_closed_by_x = False
        self.reject()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.btn_cancel.setFocus()

    def closeEvent(self, event) -> None:
        super().closeEvent(event)
