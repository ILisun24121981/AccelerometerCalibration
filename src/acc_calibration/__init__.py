import gc
from typing import Optional
import numpy as np
from PyQt6.QtWidgets import QApplication

from acc_calibration.controllers.calibration_controller import CalibrationController

__all__ = [
    "analyze_signal",
    "open_settings_window",
]


def analyze_signal(variable_name: str, raw_data: np.ndarray) -> None:
    """Публичная точка входа для анализа сигнала и проведения калибровки конкретной оси.

    Args:
        variable_name: Имя переменной/канала из хоста (должно содержать X, Y или Z).
        raw_data: Одномерный массив отсчетов акселерометра.
    """
    controller: Optional[CalibrationController] = None
    data_copy = np.asarray(raw_data, dtype=float)

    try:
        controller = CalibrationController(variable_name=variable_name, raw_data=data_copy)
        controller.handle_startup_session(force_settings=False)
    except RuntimeError as e:
        # Критические ошибки I/O уже показаны пользователю через ManagersErrors
        print(f"[Акселерометр] Выполнение прервано: {e}")
    finally:
        if controller is not None:
            controller.shutdown()
            del controller
        del data_copy

        app = QApplication.instance()
        if app is not None:
            app.processEvents()
        gc.collect()


def open_settings_window(
    variable_name: str = "sensor_X",
    raw_data: Optional[np.ndarray] = None,
) -> None:
    """Публичная точка входа для открытия окна глобальных настроек модуля из хоста."""
    controller: Optional[CalibrationController] = None
    stub_data = np.asarray(raw_data, dtype=float) if raw_data is not None else np.zeros(10, dtype=float)

    try:
        controller = CalibrationController(variable_name=variable_name, raw_data=stub_data)
        controller.handle_startup_session(force_settings=True)
    except RuntimeError as e:
        print(f"[Акселерометр] Ошибка при работе с настройками: {e}")
    finally:
        if controller is not None:
            controller.shutdown()
            del controller
        del stub_data

        app = QApplication.instance()
        if app is not None:
            app.processEvents()
        gc.collect()
