from typing import Optional, Dict, Any, Tuple
import numpy as np
from PyQt6.QtWidgets import QApplication

from acc_calibration.models.managers.settings_manager import SettingsManager
from acc_calibration.models.managers.calibration_session_manager import CalibrationSessionManager
from acc_calibration.models.filtration.filter_context import FilterContext
from acc_calibration.models.filtration.filter_factory import FilterFactory
from acc_calibration.views.logic.plot_view import PlotView


class SignalAnalysisController:
    """Контроллер интерактивного анализа сигнала и настройки фильтров (PlotView)."""

    def __init__(self, settings_manager: SettingsManager, session_manager: CalibrationSessionManager):
        self.settings_manager = settings_manager
        self.session_manager = session_manager

        self.model: Optional[FilterContext] = None
        self.view: Optional[PlotView] = None

        self.target_variable_name: str = ""
        self._raw_data: Optional[np.ndarray] = None
        self._t: Optional[np.ndarray] = None
        self._calib_settings: Optional[Dict[str, Any]] = None
        self._last_results: Optional[Dict[str, Any]] = None

    def prepare_pipeline(
        self,
        variable_name: str,
        raw_data: np.ndarray,
        calib_settings: Dict[str, Any],
    ) -> None:
        """Инициализирует контекст фильтра и временную ось без обращения к диску."""
        self._raw_data = raw_data
        self._calib_settings = calib_settings

        v_name_upper = variable_name.upper()
        axis_key = (
            "X" if "X" in v_name_upper
            else "Y" if "Y" in v_name_upper
            else "Z" if "Z" in v_name_upper
            else None
        )
        if not axis_key:
            raise ValueError(
                f"Не удалось определить ось из имени переменной: '{variable_name}'. Ожидается X, Y или Z."
            )

        ranges = self._calib_settings.get("measurement_ranges", {}).get(axis_key)
        if not ranges or "min" not in ranges or "max" not in ranges:
            raise ValueError(f"В конфигурации отсутствуют measurement_ranges для оси {axis_key}")

        initial_filter, sampling_rate = FilterFactory.create_from_dict(self._calib_settings)
        self.model = FilterContext(strategy=initial_filter)

        search_mode = self.model.determine_search_mode(
            self._raw_data, float(ranges["min"]), float(ranges["max"])
        )
        self.target_variable_name = f"{axis_key}{search_mode}"

        n_samples = len(self._raw_data)
        self._t = np.linspace(0, n_samples / sampling_rate, n_samples, endpoint=False)
    def run_interactive_analysis(self) -> Tuple[bool, Optional[float]]:
        """Запускает модальное окно PlotView и сохраняет ось при подтверждении."""
        active_win = QApplication.activeWindow()

        self.view = PlotView(parent=None)
        self.view.on_filter_change_callback = self.handle_filter_change
        self.view.on_param_change_callback = self.handle_param_change
        self.view.on_sampling_rate_change_callback = self.handle_sampling_rate_change

        available_filters = list(FilterFactory._MAPPING.keys())
        self._last_results = self.model.process_data(self._raw_data)

        self.view.display(
            self._t,
            self._raw_data,
            self._last_results,
            available_filters,
            self._calib_settings,
            self.target_variable_name,
            self.model.search_mode,
            lang=self.settings_manager.current_lang,
        )
        self.view.exec()

        if self.view.user_decision == "accept":
            self.session_manager.save_intermediate_axis(
                self.target_variable_name,
                self._last_results,
                self._calib_settings,
                parent=active_win,
            )
            return True, float(self._last_results["max_value"])

        self.session_manager.check_and_cleanup_empty_file(parent=active_win)
        return False, None

    def _update_model_and_view(self, filter_name: str) -> None:
        if not self.model or self._calib_settings is None:
            return
        try:
            new_filter, sampling_rate = FilterFactory.create_from_dict(self._calib_settings)
            self.model.strategy = new_filter
            self._last_results = self.model.process_data(self._raw_data)
            self._last_results["search_mode"] = self.model.search_mode

            n_samples = len(self._raw_data)
            self._t = np.linspace(0, n_samples / sampling_rate, n_samples, endpoint=False)

            if self.view:
                self.view.update_plot(self._t, self._last_results)
        except Exception as e:
            print(f"⚠️ Ошибка пересчета фильтра '{filter_name}': {e}")

    def handle_filter_change(self, filter_name: str) -> None:
        self._calib_settings["active_filter"] = filter_name
        if self.view:
            self.view.rebuild_parameter_inputs(filter_name, self._calib_settings)
        self._update_model_and_view(filter_name)

    def handle_param_change(self, param_name: str, value_text: str) -> None:
        filter_name = self._calib_settings.get("active_filter")
        try:
            val = float(value_text) if "." in value_text else int(value_text)
        except ValueError:
            return

        if param_name == "window_length" and isinstance(val, int):
            max_allowed = len(self._raw_data)
            if val > max_allowed:
                val = max_allowed - 1 if max_allowed % 2 == 0 else max_allowed
                if val < 3:
                    val = 3
                print(f"⚠️ Введенное окно больше длины буфера ({max_allowed}). Ограничено до: {val}")

        self._calib_settings.setdefault("filters", {}).setdefault(filter_name, {})[param_name] = val
        self._update_model_and_view(filter_name)

    def handle_sampling_rate_change(self, sr_text: str) -> None:
        try:
            self._calib_settings["sampling_rate"] = float(sr_text)
            filter_name = self._calib_settings.get("active_filter")
            if filter_name:
                self._update_model_and_view(filter_name)
        except ValueError:
            pass

    def shutdown(self) -> None:
        if self.view:
            try:
                self.view.on_filter_change_callback = None
                self.view.on_param_change_callback = None
                self.view.on_sampling_rate_change_callback = None
                self.view.setParent(None)
                self.view.deleteLater()
            except Exception:
                pass
            self.view = None

        self._raw_data = None
        self._t = None
        self._last_results = None
        self._calib_settings = None
        self.model = None
        self.settings_manager = None
        self.session_manager = None
