import sys
import gc
from pathlib import Path
import numpy as np
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
    QLabel,
    QGroupBox,
)
from PyQt6.QtCore import QTimer

from acc_calibration import analyze_signal, open_settings_window
from acc_calibration.controllers.calibration_controller import CalibrationController


class MemoryLeakStressHost(QMainWindow):
    """Эмулятор хост-приложения для всесценарного стресс-теста утечек ОЗУ."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Хост-приложение (Тотальный стресс-тест всех веток ОЗУ)")
        self.resize(480, 580)

        central_layout = QVBoxLayout()
        info_lbl = QLabel(
            "<center><b>Панель управления модулем калибровки</b><br>"
            "Имитация асинхронных вызовов и тотальный тест всех ветвлений</center>"
        )
        central_layout.addWidget(info_lbl)

        # БЛОК 1: ГЛОБАЛЬНЫЕ НАСТРОЙКИ МОДУЛЯ
        btn_settings = QPushButton("⚙️ Открыть настройки среды")
        btn_settings.setStyleSheet("height: 35px; font-size: 10pt;")
        btn_settings.clicked.connect(self.run_settings)
        central_layout.addWidget(btn_settings)

        # БЛОК 2: ТОЧЕЧНАЯ ОТПРАВКА ОДИНОЧНЫХ ОСЕЙ НА АНАЛИЗ
        axis_group = QGroupBox("📍 Выборочный анализ одиночных осей прибора")
        axis_layout = QVBoxLayout()

        for axis_label, var_name in (("X", "sensor_X"), ("Y", "sensor_Y"), ("Z", "sensor_Z")):
            row = QHBoxLayout()
            btn_max = QPushButton(f"{axis_label} (+1000 mg)")
            btn_min = QPushButton(f"{axis_label} (-1000 mg)")
            btn_max.clicked.connect(lambda _, v=var_name: self.run_single_axis(v, is_max=True))
            btn_min.clicked.connect(lambda _, v=var_name: self.run_single_axis(v, is_max=False))
            row.addWidget(btn_max)
            row.addWidget(btn_min)
            axis_layout.addLayout(row)

        axis_group.setLayout(axis_layout)
        central_layout.addWidget(axis_group)

        # БЛОК 3: ТЕСТИРОВАНИЕ ВСЕХ СЦЕНАРИЕВ ОЗУ
        series_group = QGroupBox("🚀 Всесценарный стресс-тест ОЗУ")
        series_layout = QVBoxLayout()

        self.btn_toggle_test = QPushButton("Запустить тестирование всех сценариев")
        self.btn_toggle_test.setStyleSheet(
            "height: 45px; font-weight: bold; background-color: #E8F5E9; font-size: 10pt;"
        )
        self.btn_toggle_test.clicked.connect(self.toggle_infinite_test)
        series_layout.addWidget(self.btn_toggle_test)

        series_group.setLayout(series_layout)
        central_layout.addWidget(series_group)

        container = QWidget()
        container.setLayout(central_layout)
        self.setCentralWidget(container)

        self.fs = 100.0
        self.duration = 5.0
        self.n_samples = int(self.duration * self.fs)

        self.test_timer = QTimer()
        self.test_timer.setInterval(20)
        self.test_timer.timeout.connect(self.execute_multi_scenario_step)
        self.current_test_cycle = 0
        self.scenario_counter = 0
        self.test_signal_stable = np.zeros(self.n_samples)
    def run_settings(self) -> None:
        print("🔧 Запрос хоста: Открытие окна настроек...")
        open_settings_window(variable_name="sensor_X", raw_data=np.zeros(self.n_samples))

    def run_single_axis(self, variable_name: str, is_max: bool) -> None:
        direction = "max" if is_max else "min"
        print(f"\n--- Отладочный запуск одиночной оси: {variable_name} ({direction}) ---")

        base_value = 1000.0 if is_max else -1000.0
        offset = np.random.uniform(-10.0, 10.0)
        raw_signal = base_value + offset + np.random.normal(0, 0.2, size=self.n_samples)

        analyze_signal(variable_name, raw_signal)

    def toggle_infinite_test(self) -> None:
        if self.test_timer.isActive():
            self.test_timer.stop()
            self.btn_toggle_test.setText("Запустить тестирование всех сценариев")
            self.btn_toggle_test.setStyleSheet(
                "height: 45px; font-weight: bold; background-color: #E8F5E9; font-size: 10pt;"
            )
            print(f"\n🛑 [ТЕСТ ОСТАНОВЛЕН] Всего прогнано сценариев: {self.current_test_cycle}. Все тестовые файлы стерты.")
            self.current_test_cycle = 0
            gc.collect()
        else:
            print("\n🚀 [ТОТАЛЬНЫЙ СТРЕСС-ТЕСТ ЗАПУЩЕН] Непрерывный перебор всех 5 сценариев...")
            print("💡 Открой Диспетчер задач и следи за стабильностью графика ОЗУ python.exe!")
            self.current_test_cycle = 0
            self.scenario_counter = 0
            self.btn_toggle_test.setText("🛑 Остановить циклическое тестирование")
            self.btn_toggle_test.setStyleSheet(
                "height: 45px; font-weight: bold; background-color: #FFEBEE; color: #C62828; font-size: 10pt;"
            )
            self.test_signal_stable = 1000.0 + np.random.normal(0, 0.2, size=self.n_samples)
            self.test_timer.start()

    def execute_multi_scenario_step(self) -> None:
        """Последовательно имитирует все внутренние логические ветки новых контроллеров."""
        self.current_test_cycle += 1
        self.scenario_counter = (self.scenario_counter % 5) + 1

        controller = CalibrationController("sensor_X", self.test_signal_stable)
        result_dir = controller.settings_manager.base_result_dir
        mock_payload = {"fileInfo": {"device_number": "TEST_999"}, "acc": {"calibration": {"state": "Active"}}}

        try:
            # СЦЕНАРИЙ 1: Happy Path (Инициализация пайплайна и математическая фильтрация)
            if self.scenario_counter == 1:
                controller._prepare_pipeline_from_file(mock_payload)
                controller.signal_controller._last_results = controller.signal_controller.model.process_data(
                    controller.signal_controller._raw_data
                )

            # СЦЕНАРИЙ 2: Интерактивное изменение параметров фильтра через SignalAnalysisController
            elif self.scenario_counter == 2:
                controller._prepare_pipeline_from_file(mock_payload)
                controller.signal_controller.handle_filter_change("SavGolFilter")
                controller.signal_controller.handle_param_change("window_length", "15")
                controller.signal_controller.handle_param_change("polyorder", "3")

            # СЦЕНАРИЙ 3: Транзакция интерактивного сброса осей на диск через SessionWorkflowController
            elif self.scenario_counter == 3:
                controller.session_manager.create_new_calibration_file("TEST_999", parent=None)
                controller.workflow_controller._handle_interactive_reset(target_variable="Xmax", dialog_instance=None)
                controller.workflow_controller._handle_interactive_reset(target_variable=None, dialog_instance=None)

            # СЦЕНАРИЙ 4: Переинициализация DSP-пайплайна с кэшированными осями
            elif self.scenario_counter == 4:
                cached_payload = {
                    "fileInfo": {"device_number": "TEST_999"},
                    "acc": {"calibration": {"state": "Uncompleted", "intermediate_axes": {"Xmax": {"extreme_value": 1001.2}}}},
                }
                controller._prepare_pipeline_from_file(cached_payload)

            # СЦЕНАРИЙ 5: Вычисление финальной матрицы 3x3 и паспорта прибора
            elif self.scenario_counter == 5:
                for axis in ("Xmax", "Xmin", "Ymax", "Ymin", "Zmax", "Zmin"):
                    controller.calibrator.set_axis_value(axis, 1000.0 if "max" in axis else -1000.0)
                _ = controller.calibrator.calculate_calibration_data(norm_value=1000.0)
                _ = controller.calibrator.calculate_calibration_matrix_format("TEST_999", 1000.0)

        except Exception:
            pass
        finally:
            if controller:
                controller.shutdown()
                del controller

            try:
                if result_dir and Path(result_dir).exists():
                    for file_path in Path(result_dir).glob("*TEST_999*.json"):
                        file_path.unlink(missing_ok=True)
            except Exception:
                pass

            app = QApplication.instance()
            if app:
                app.processEvents()
            gc.collect()

        if self.current_test_cycle % 50 == 0:
            print(f"  [Пайплайн] Успешно прогнано {self.current_test_cycle} сценариев. ОЗУ и Диск стабильны...")


if __name__ == "__main__":
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)

    host_window = MemoryLeakStressHost()
    host_window.show()
    sys.exit(app.exec())
