from PyQt6 import QtCore
from PyQt6.QtWidgets import QDialog
from acc_calibration.views.generated.ui_select_file_dialog import Ui_SelectFileDialog


class SelectFileDialog(QDialog, Ui_SelectFileDialog):
    """Модальное окно выбора сценария работы при отсутствии или повреждении файла калибровки."""

    def __init__(self, lang: str = "English", parent=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setupUi(self)
        self.result_mode = None

        self.loc = {
            "Russian": {
                "title": "Настройка файла калибровки",
                "msg": "<b>Файл калибровки не найден или поврежден. Что вы хотите сделать?</b>",
                "btn_select": "Выбрать существующий файл",
                "btn_create": "Создать новый файл",
            },
            "English": {
                "title": "Calibration File Setup",
                "msg": "<b>Calibration file not found or corrupted. What would you like to do?</b>",
                "btn_select": "Select Existing File",
                "btn_create": "Create New File",
            },
        }
        lp = self.loc.get(lang, self.loc["English"])

        self.setWindowTitle(lp["title"])
        self.lbl_msg.setText(lp["msg"])
        self.btn_select.setText(lp["btn_select"])
        self.btn_create.setText(lp["btn_create"])

        self.btn_select.clicked.connect(lambda: self._done("select"))
        self.btn_create.clicked.connect(lambda: self._done("create"))

    def _done(self, mode: str) -> None:
        self.result_mode = mode
        self.accept()
