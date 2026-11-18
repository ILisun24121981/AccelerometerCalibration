from pathlib import Path
from typing import Optional, Dict, Any
import numpy as np
from PyQt6.QtWidgets import QApplication

from acc_calibration.models.managers.settings_manager import SettingsManager
from acc_calibration.models.managers.calibration_file_manager import CalibrationFileManager
from acc_calibration.models.managers.calibration_session_manager import CalibrationSessionManager
from acc_calibration.models.calibrator import Calibrator

from acc_calibration.controllers.signal_analysis_controller import SignalAnalysisController
from acc_calibration.controllers.session_workflow_controller import SessionWorkflowController


class CalibrationController:
    """Главный оркестратор модуля калибровки. Управляет маршрутизацией по схеме SessionFileFlow."""

    def __init__(self, variable_name: str, raw_data: np.ndarray):
        self.settings_manager = SettingsManager(parent=None)
        self.file_manager = CalibrationFileManager()
        self.session_manager = CalibrationSessionManager(self.settings_manager, self.file_manager)
        self.calibrator = Calibrator()

        self.signal_controller = SignalAnalysisController(self.settings_manager, self.session_manager)
        self.workflow_controller = SessionWorkflowController(
            self.settings_manager, self.file_manager, self.session_manager, self.calibrator
        )

        self._variable_name = variable_name
        self._current_raw_data = raw_data
        self._current_calibration_settings: Optional[Dict[str, Any]] = None

    def show_settings_dialog(self) -> None:
        """Открывает окно глобальных настроек модуля."""
        if self._current_calibration_settings is None:
            self._current_calibration_settings = self.settings_manager.load_calibration_settings()
        self.workflow_controller.show_settings_dialog(self._current_calibration_settings)

    def handle_startup_session(self, force_settings: bool = False) -> None:
        """Главная точка запуска сессии калибровки согласно диаграмме переходов."""
        active_win = QApplication.activeWindow()

        if (
            not self.settings_manager.app_settings_path.is_file()
            or not self.settings_manager.calibration_settings_path.is_file()
        ):
            force_settings = True
            self.settings_manager.ensure_default_files(parent=active_win)

        if force_settings or not self.settings_manager.validate_environment():
            self.show_settings_dialog()
            if force_settings:
                return

        status, file_data = self.workflow_controller.resolve_session_file()
        if status == "abort" or file_data is None:
            return

        self._prepare_pipeline_from_file(file_data)

        # После подтверждения перезаписи (recalibrated) или при отсутствии кэша -> сразу в PlotView
        cached_data = file_data.get("acc", {}).get("calibration", {}).get("intermediate_axes", {})
        if status == "recalibrated" or not cached_data:
            self._run_signal_and_post_flow()
        else:
            self._run_intermediate_loop(is_current_session=False)

    def _prepare_pipeline_from_file(self, file_data: dict) -> None:
        """Синхронизирует Calibrator и SignalAnalysisController с загруженным файлом."""
        cached_axes = file_data.get("acc", {}).get("calibration", {}).get("intermediate_axes", {})
        self.calibrator.sync_from_cache(cached_axes)

        self._current_calibration_settings = self.settings_manager.load_calibration_settings()
        if "Norm Value" not in self._current_calibration_settings:
            self._current_calibration_settings["Norm Value"] = 1000.0
        self.settings_manager.norm_value = float(self._current_calibration_settings["Norm Value"])

        self.signal_controller.prepare_pipeline(
            self._variable_name,
            self._current_raw_data,
            self._current_calibration_settings,
        )

    def _run_signal_and_post_flow(self) -> None:
        """Запускает окно графика и, при принятии результата, переводит в экран подтверждения."""
        accepted, extreme_val = self.signal_controller.run_interactive_analysis()
        target_var = self.signal_controller.target_variable_name

        if accepted:
            self.calibrator.set_axis_value(target_var, extreme_val)
            self._run_intermediate_loop(is_current_session=True)
        else:
            self.calibrator.set_axis_value(target_var, None)

    def _run_intermediate_loop(self, is_current_session: bool) -> None:
        """Цикл навигации между окном промежуточных результатов, сменой файла, сбросом и финалом."""
        active_win = QApplication.activeWindow()
        current_mode = is_current_session

        while True:
            decision = self.workflow_controller.run_intermediate_dialog(
                is_current_session=current_mode,
                target_variable_name=self.signal_controller.target_variable_name,
            )

            if decision == "closed_by_x":
                return

            if decision == "reset_all":
                print("🔄 Нажато 'Сбросить все'. Подготовка файла и переход к PlotView.")
                fresh_data = self.session_manager.prepare_recalibration_branch(parent=active_win)
                self._prepare_pipeline_from_file(fresh_data)
                self._run_signal_and_post_flow()
                return

            if decision == "change_file":
                prev_path = self.settings_manager.calibration_file_path
                self.settings_manager.save_setting("Last Calibration File Path", "", parent=None)
                self.settings_manager.calibration_file_path = Path("")

                status, fresh_data = self.workflow_controller.resolve_session_file()
                if status == "abort" or fresh_data is None:
                    self.settings_manager.calibration_file_path = prev_path
                    if prev_path and prev_path.is_file():
                        self.settings_manager.save_setting("Last Calibration File Path", str(prev_path), parent=None)
                    current_mode = False
                    continue

                self._prepare_pipeline_from_file(fresh_data)
                fresh_cache = fresh_data.get("acc", {}).get("calibration", {}).get("intermediate_axes", {})
                if status == "recalibrated" or not fresh_cache:
                    self._run_signal_and_post_flow()
                else:
                    current_mode = False
                    continue
                return

            if decision in ("continue", "close"):
                if not current_mode:
                    self._run_signal_and_post_flow()
                return

            if decision == "finish":
                # По диаграмме: и 'Завершить калибровку', и 'Продолжить сбор' в FinalReportDialog -> End
                self.workflow_controller.run_final_report_flow(self._current_calibration_settings)
                return

    def shutdown(self) -> None:
        """Безопасная каскадная деаллокация всех под-контроллеров и ресурсов."""
        if self.signal_controller:
            self.signal_controller.shutdown()
            self.signal_controller = None

        if self.workflow_controller:
            self.workflow_controller.shutdown()
            self.workflow_controller = None

        if self.calibrator:
            self.calibrator.clear_ram()
            self.calibrator = None

        self._current_raw_data = None
        self._current_calibration_settings = None
        self.settings_manager = None
        self.file_manager = None
        self.session_manager = None

        print("✨ [Изоляция памяти] Модуль успешно деаллоцирован, все связи разорваны.")
