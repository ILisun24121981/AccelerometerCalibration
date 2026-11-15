import sys
import gc
import time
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
from acc_calibration import analyze_signal, open_settings_window


class MockHostApplication(QMainWindow):
    """Эмулятор реального хост-приложения для комплексной отладки оконных циклов."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Хост-приложение (Расширенный режим отладки)")
        self.resize(480, 520)

        central_layout = QVBoxLayout()

        info_lbl = QLabel(
            "<center><b>Панель управления встраиваемым модулем калибровки</b><br>"
            "Имитация асинхронных вызовов из главного интерфейса хоста</center>"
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

        # БЛОК 3: ЗАПУСК ПОЛНОЙ АВТОМАТИЧЕСКОЙ СЕРИИ ИЗ 6 ОСЕЙ
        series_group = QGroupBox("🚀 Комплексный прогон")
        series_layout = QVBoxLayout()

        btn_run_series = QPushButton("Запустить полную серию калибровок (6 осей подряд)")
        btn_run_series.setStyleSheet("height: 45px; font-weight: bold; background-color: #E3F2FD; font-size: 10pt;")
        btn_run_series.clicked.connect(self.run_calibration_series)
        series_layout.addWidget(btn_run_series)

        series_group.setLayout(series_layout)
        central_layout.addWidget(series_group)

        container = QWidget()
        container.setLayout(central_layout)
        self.setCentralWidget(container)

        self.fs = 100.0
        self.duration = 5.0
        self.n_samples = int(self.duration * self.fs)
    def run_settings(self) -> None:
        """Слот хоста: Вызов окна глобальной конфигурации параметров среды."""
        print("🔧 Запрос хоста: Открытие окна настроек...")
        open_settings_window(variable_name="sensor_X", raw_data=np.zeros(self.n_samples))

    def run_single_axis(self, variable_name: str, is_max: bool) -> None:
        """Слот хоста: Имитация точечной отправки одиночного замера конкретной оси прибора."""
        direction = "max" if is_max else "min"
        print(f"\n--- Отладочный запуск одиночной оси: {variable_name} ({direction}) ---")

        base_value = 1000.0 if is_max else -1000.0
        offset = np.random.uniform(-10.0, 10.0)
        raw_signal = base_value + offset + np.random.normal(0, 0.2, size=self.n_samples)

        analyze_signal(variable_name, raw_signal)
        self._scan_residual_memory(signal_size=len(raw_signal))

    def _scan_residual_memory(self, signal_size: int) -> None:
        """Сканирует ОЗУ на наличие неубранных объектов модуля после закрытия окна."""
        time.sleep(0.1)
        app = QApplication.instance()
        if app:
            app.processEvents()
        gc.collect()

        total_leaks = []
        for obj in gc.get_objects():
            obj_type = type(obj)
            type_name = obj_type.__name__

            if (
                hasattr(obj_type, "__module__")
                and isinstance(obj_type.__module__, str)
                and obj_type.__module__.startswith("acc_calibration")
            ):
                total_leaks.append(f"Класс пакета: {type_name}")
                continue

            if isinstance(obj, np.ndarray) and obj.base is None and obj.size == signal_size:
                total_leaks.append(f"Массив numpy.ndarray (Размер: {obj.size})")
                continue

            if isinstance(obj, str) and "acc_calibration" in obj:
                if "total_leaks" not in obj and not obj.startswith("sys.modules"):
                    total_leaks.append(f"Строковый след в ОЗУ: '{obj[:30]}...'")

        print(f"\n📊 [ТОТАЛЬНЫЙ КОНТРОЛЬ ПАМЯТИ] Найдено остаточных следов проекта: {len(total_leaks)}")
        if total_leaks:
            print("📋 Список удержанных ресурсов:")
            for leak in total_leaks[:10]:
                print(f"  • {leak}")
        else:
            print("🏆 ИДЕАЛЬНО! В ОЗУ хоста не осталось ни единого байта или следа от вашего модуля.")
        print()

    def run_calibration_series(self) -> None:
        """Слот хоста: Последовательный сквозной запуск всех 6 положений прибора."""
        print("\n⚡ Запрос хоста: Инициализация полной серии калибровок прибора (6 осей)...")
        steps = [
            ("Шаг 1: Поиск Xmax", "sensor_X", 1002.0),
            ("Шаг 2: Поиск Xmin", "sensor_X", -996.0),
            ("Шаг 3: Поиск Ymax", "sensor_Y", 1004.0),
            ("Шаг 4: Поиск Ymin", "sensor_Y", -1002.0),
            ("Шаг 5: Поиск Zmax", "sensor_Z", 998.0),
            ("Шаг 6: Поиск Zmin", "sensor_Z", -998.0),
        ]
        for label, var_name, mean_val in steps:
            print(f"\n--- {label} ---")
            raw_data = mean_val + np.random.normal(0, 0.1, size=self.n_samples)
            analyze_signal(var_name, raw_data)


if __name__ == "__main__":
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)

    host_window = MockHostApplication()
    host_window.show()
    sys.exit(app.exec())
