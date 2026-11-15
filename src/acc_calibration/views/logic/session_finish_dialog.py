from PyQt6 import QtCore
from PyQt6.QtWidgets import QDialog
from acc_calibration.views.generated.ui_session_finish_dialog import Ui_SessionFinishDialog


class SessionFinishDialog(QDialog, Ui_SessionFinishDialog):
    """Диалог подтверждения успешного закрытия всей калибровочной сессии прибора."""

    def __init__(self, lang: str = "English", parent=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setupUi(self)

        self.loc = {
            "Russian": {
                "title": "Завершение сессии",
                "msg": "<b>Все калибровки выполнены. Завершить сессию калибровок с формированием файла отчета?</b>",
                "btn_ok": "ОК",
                "btn_cancel": "Отмена",
            },
            "English": {
                "title": "Session Completion",
                "msg": "<b>All calibrations completed. Finish the calibration session and generate the report file?</b>",
                "btn_ok": "OK",
                "btn_cancel": "Cancel",
            },
        }
        lp = self.loc.get(lang, self.loc["English"])

        self.setWindowTitle(lp["title"])
        self.lbl_msg.setText(lp["msg"])
        self.btn_ok.setText(lp["btn_ok"])
        self.btn_cancel.setText(lp["btn_cancel"])

        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel.clicked.connect(self.reject)
