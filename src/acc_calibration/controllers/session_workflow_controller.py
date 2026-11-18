from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from PyQt6.QtWidgets import QDialog, QFileDialog, QApplication

from acc_calibration.models.managers.settings_manager import SettingsManager
from acc_calibration.models.managers.calibration_file_manager import CalibrationFileManager
from acc_calibration.models.managers.calibration_session_manager import CalibrationSessionManager
from acc_calibration.models.calibrator import Calibrator

from acc_calibration.views.logic.select_file_dialog import SelectFileDialog
from acc_calibration.views.logic.create_file_dialog import CreateFileDialog
from acc_calibration.views.logic.calibration_override_dialog import CalibrationOverrideDialog
from acc_calibration.views.logic.intermediate_dialog import IntermediateDialog
from acc_calibration.views.logic.final_report_dialog import FinalReportDialog
from acc_calibration.views.logic.save_success_dialog import SaveSuccessDialog
from acc_calibration.views.logic.session_finish_dialog import SessionFinishDialog
from acc_calibration.views.logic.settings_dialog import SettingsDialog


class SessionWorkflowController:
    """Контроллер диалоговых сценариев сессии, настроек и финального отчета."""

    def __init__(
        self,
        settings_manager: SettingsManager,
        file_manager: CalibrationFileManager,
        session_manager: CalibrationSessionManager,
        calibrator: Calibrator,
    ):
        self.settings_manager = settings_manager
        self.file_manager = file_manager
        self.session_manager = session_manager
        self.calibrator = calibrator

    def show_settings_dialog(self, calib_settings: Dict[str, Any]) -> None:
        """Отображает глобальное окно конфигурации параметров среды."""
        current_data = {
            "Language": self.settings_manager.current_lang,
            "Calibration result folder": str(self.settings_manager.base_result_dir),
            "Norm Value": float(calib_settings.get("Norm Value", 1000.0)),
        }

        active_win = QApplication.activeWindow()
        dialog = SettingsDialog(current_settings=current_data, parent=active_win)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_settings = dialog.get_configured_settings()
            raw_lang = new_settings["Language"].strip()
            if raw_lang.startswith(("Rus", "rus")):
                raw_lang = "Russian"
            elif raw_lang.startswith(("Eng", "eng")):
                raw_lang = "English"

            self.settings_manager.current_lang = raw_lang
            self.settings_manager.base_result_dir = Path(new_settings["Calibration result folder"])

            if "Norm Value" in new_settings:
                calib_settings["Norm Value"] = float(new_settings["Norm Value"])
                self.settings_manager.norm_value = float(new_settings["Norm Value"])
            self.settings_manager.save_calibration_settings(calib_settings, parent=active_win)

    def ensure_valid_file_workflow(self) -> bool:
        """Цикл выбора или создания файла сессии через FileInfoDialog -> NewCalibrationDialog / QFileDialog."""
        c_path = self.settings_manager.calibration_file_path
        if c_path and c_path.is_file():
            return True

        active_win = QApplication.activeWindow()
        while True:
            init_dlg = SelectFileDialog(lang=self.settings_manager.current_lang, parent=active_win)
            if init_dlg.exec() != QDialog.DialogCode.Accepted or not init_dlg.result_mode:
                return False

            if init_dlg.result_mode == "select":
                file_filter = "JSON Files (*.json)"
                caption = (
                    "Select Calibration File"
                    if self.settings_manager.current_lang == "English"
                    else "Выберите файл калибровки"
                )
                selected_file, _ = QFileDialog.getOpenFileName(
                    None, caption, str(self.settings_manager.base_result_dir), file_filter
                )
                if selected_file:
                    self.settings_manager.save_setting("Last Calibration File Path", selected_file, parent=active_win)
                    self.settings_manager.calibration_file_path = Path(selected_file).resolve()
                    return True
                continue

            if init_dlg.result_mode == "create":
                new_dlg = CreateFileDialog(lang=self.settings_manager.current_lang, parent=active_win)
                if new_dlg.exec() == QDialog.DialogCode.Accepted and new_dlg.device_number:
                    self.session_manager.create_new_calibration_file(
                        new_dlg.device_number, is_empty=True, parent=active_win
                    )
                    return True
                continue

            return False
    def resolve_session_file(self) -> Tuple[str, Optional[dict]]:
        """Проверяет файл сессии и обрабатывает CalibrationOverrideDialog.
        Возвращает кортеж (статус, данные_файла):
        - ('abort', None) -> закрытие на крестик / отмена выбора файла
        - ('recalibrated', fresh_data) -> подтверждена перезапись -> сразу в PlotView
        - ('ok', file_data) -> обычный запуск (проверка кэша осей)
        """
        active_win = QApplication.activeWindow()
        while True:
            if not self.ensure_valid_file_workflow():
                return "abort", None

            file_data = self.file_manager.read_json(self.settings_manager.calibration_file_path, parent=active_win)
            if not file_data or file_data.get("acc", {}).get("calibration", {}).get("state") != "Completed":
                return "ok", file_data

            current_dev_num = file_data.get("fileInfo", {}).get("device_number", "unknown")
            warn_dlg = CalibrationOverrideDialog(
                device_number=current_dev_num,
                result_path=self.settings_manager.calibration_file_path,
                lang=self.settings_manager.current_lang,
                parent=None,
            )
            result = warn_dlg.exec()

            if result == QDialog.DialogCode.Accepted:
                print("💥 Перезапись подтверждена. Запуск ветвления подготовки файла.")
                fresh_data = self.session_manager.prepare_recalibration_branch(parent=active_win)
                self.calibrator.clear_ram()
                return "recalibrated", fresh_data

            if getattr(warn_dlg, "is_closed_by_x", False):
                print("[Акселерометр] Варнинг закрыт через 'X'/Esc. Прерывание работы модуля.")
                return "abort", None

            print("↩️ Нажато 'Сменить файл'. Возврат к FileInfoDialog.")
            self.settings_manager.save_setting("Last Calibration File Path", "", parent=None)
            self.settings_manager.calibration_file_path = Path("")

    def run_intermediate_dialog(
        self,
        is_current_session: bool,
        target_variable_name: Optional[str],
    ) -> str:
        """Показывает окно промежуточных результатов."""
        active_win = QApplication.activeWindow()
        dialog = IntermediateDialog(lang=self.settings_manager.current_lang, parent=None)

        if is_current_session:
            dialog.on_reset_callback = lambda: self._handle_reset_current_axis(target_variable_name, dialog)
        else:
            dialog.on_reset_callback = lambda: self._handle_reset_all_and_close(dialog)

        file_data = self.file_manager.read_json(self.settings_manager.calibration_file_path, parent=active_win)
        current_dev_num = file_data.get("fileInfo", {}).get("device_number", "unknown")
        cached_axes = file_data.get("acc", {}).get("calibration", {}).get("intermediate_axes", {})

        decision = dialog.display(
            self.calibrator.get_axes_snapshot(),
            cached_axes,
            str(self.settings_manager.calibration_file_path),
            current_dev_num,
            target_variable_name if is_current_session else None,
            is_current_session,
        )

        is_closed_by_x = getattr(dialog, "is_closed_by_x", False)
        try:
            dialog.on_reset_callback = None
            dialog.setParent(None)
            dialog.deleteLater()
        except Exception:
            pass

        if is_closed_by_x:
            print("[Акселерометр] Окно промежуточных результатов закрыто через 'X'/Esc.")
            return "closed_by_x"

        return decision

    def _handle_reset_current_axis(self, target_variable: Optional[str], dialog_instance) -> None:
        """Сброс только текущей измеренной оси (остаемся в IntermediateDialog)."""
        if not target_variable:
            return
        active_win = QApplication.activeWindow()
        print(f"🔄 Сброс текущей оси: {target_variable}")

        fresh_cache = self.session_manager.reset_single_intermediate_axis(target_variable, parent=active_win)
        self.calibrator.sync_from_cache(fresh_cache)

        if dialog_instance:
            dialog_instance.refresh_ui_content(
                axes_values=self.calibrator.get_axes_snapshot(),
                all_results_meta=fresh_cache,
            )

    @staticmethod
    def _handle_reset_all_and_close(dialog_instance) -> None:
        """При нажатии 'Сбросить все' закрываем IntermediateDialog с решением 'reset_all'."""
        if dialog_instance:
            dialog_instance.is_closed_by_x = False
            dialog_instance.user_decision = "reset_all"
            dialog_instance.accept()

    def run_final_report_flow(self, calib_settings: Dict[str, Any]) -> bool:
        """Финализирует калибровку. Возвращает True при завершении и False при нажатии 'Продолжить сбор'."""
        active_win = QApplication.activeWindow()
        calib_data = self.calibrator.calculate_calibration_data(norm_value=self.settings_manager.norm_value)

        fresh_data = self.file_manager.read_json(self.settings_manager.calibration_file_path, parent=active_win)
        current_dev_num = fresh_data.get("fileInfo", {}).get("device_number", "unknown")
        current_cache = fresh_data.get("acc", {}).get("calibration", {}).get("intermediate_axes", {})
        filter_info = {axis: "Applied" for axis in current_cache.keys()}

        final_dialog = FinalReportDialog(lang=self.settings_manager.current_lang, parent=None)
        is_accepted, final_norm = final_dialog.display(
            calib_results=calib_data,
            filter_info=filter_info,
            default_norm=self.settings_manager.norm_value,
        )

        if not is_accepted:
            return False

        calib_settings["Norm Value"] = float(final_norm)
        self.settings_manager.norm_value = float(final_norm)
        self.settings_manager.save_calibration_settings(calib_settings, parent=active_win)

        old_matrix_format = self.calibrator.calculate_calibration_matrix_format(
            device_number=current_dev_num, norm_value=final_norm
        )
        target_result_structure = {
            "timestamp": datetime.now().strftime("%Y_%m_%d_%H_%M"),
            "offsets": old_matrix_format["offsets"],
            "matrix": old_matrix_format["matrix"],
        }

        self.session_manager.save_final_calibration_matrix(target_result_structure, parent=active_win)
        self.calibrator.clear_ram()

        success_dlg = SaveSuccessDialog(
            filename=self.settings_manager.calibration_file_path.name,
            folder_path=str(self.settings_manager.base_result_dir),
            lang=self.settings_manager.current_lang,
            parent=active_win,
        )
        success_dlg.exec()

        print("🧹 Сессия калибровки акселерометра успешно завершена. Путь в AppSettings занулен.")
        self.settings_manager.save_setting("Last Calibration File Path", "", parent=active_win)

        post_file_data = self.file_manager.read_json(self.settings_manager.calibration_file_path, parent=active_win)
        file_info = post_file_data.get("fileInfo", {})
        raw_limit = file_info.get("RequiredCalibrations", file_info.get("calibrations_count", "5"))
        try:
            limit_val = int(raw_limit)
        except (ValueError, TypeError):
            limit_val = 5

        if self.session_manager.count_completed_states(post_file_data, is_root=True) >= limit_val:
            finish_dlg = SessionFinishDialog(lang=self.settings_manager.current_lang, parent=None)
            finish_dlg.exec()

        return True

    def shutdown(self) -> None:
        self.settings_manager = None
        self.file_manager = None
        self.session_manager = None
        self.calibrator = None
