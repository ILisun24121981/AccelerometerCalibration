from datetime import datetime
from typing import Optional, Dict, Any, Tuple


class Calibrator:
    """Чистая математическая модель калибровки акселерометра.
    Без GUI и файлового ввода-вывода (I/O).
    """

    def __init__(self):
        self.Xmin: Optional[float] = None
        self.Xmax: Optional[float] = None
        self.Ymin: Optional[float] = None
        self.Ymax: Optional[float] = None
        self.Zmin: Optional[float] = None
        self.Zmax: Optional[float] = None

    def sync_from_cache(self, cached_data: Dict[str, Any]) -> None:
        """Накатывает сохраненные значения экстремумов из переданного словаря на поля класса."""
        self.clear_ram()
        for key in ("Xmin", "Xmax", "Ymin", "Ymax", "Zmin", "Zmax"):
            if key in cached_data:
                self.set_axis_value(key, cached_data[key].get("extreme_value"))

    def set_axis_value(self, target_name: str, value: Optional[float]) -> None:
        """Безопасно устанавливает значение конкретного экстремума."""
        if hasattr(self, target_name):
            setattr(self, target_name, float(value) if value is not None else None)

    def get_axes_snapshot(self) -> Dict[str, Optional[float]]:
        """Возвращает текущую карту экстремумов из ОЗУ."""
        return {
            "Xmax": self.Xmax,
            "Xmin": self.Xmin,
            "Ymax": self.Ymax,
            "Ymin": self.Ymin,
            "Zmax": self.Zmax,
            "Zmin": self.Zmin,
        }

    def get_calibration_status(self) -> Tuple[Dict[str, Optional[float]], bool]:
        """Возвращает снимок собранных значений и маркер готовности калибровки."""
        snapshot = self.get_axes_snapshot()
        is_completed = all(v is not None for v in snapshot.values())
        return snapshot, is_completed

    def clear_ram(self) -> None:
        """Обнуляет текущее состояние памяти."""
        self.Xmin = self.Xmax = self.Ymin = self.Ymax = self.Zmin = self.Zmax = None

    def calculate_calibration_data(self, norm_value: float = 1000.0) -> Dict[str, Any]:
        """Вычисляет калибровочные коэффициенты для отображения в GUI."""
        _, is_completed = self.get_calibration_status()
        if not is_completed:
            raise ValueError("Невозможно выполнить расчет: собраны не все экстремумы осей.")

        bx = (self.Xmax + self.Xmin) / 2.0
        by = (self.Ymax + self.Ymin) / 2.0
        bz = (self.Zmax + self.Zmin) / 2.0

        sx = (self.Xmax - self.Xmin) / 2.0
        sy = (self.Ymax - self.Ymin) / 2.0
        sz = (self.Zmax - self.Zmin) / 2.0

        sfx = norm_value / sx if sx != 0.0 else 0.0
        sfy = norm_value / sy if sy != 0.0 else 0.0
        sfz = norm_value / sz if sz != 0.0 else 0.0

        return {
            "offsets": {"X": round(bx, 6), "Y": round(by, 6), "Z": round(bz, 6)},
            "scale_ranges": {"X": round(sx, 6), "Y": round(sy, 6), "Z": round(sz, 6)},
            "scale_factors": {"X": round(sfx, 6), "Y": round(sfy, 6), "Z": round(sfz, 6)},
        }

    def calculate_calibration_matrix_format(self, device_number: str, norm_value: float = 1000.0) -> Dict[str, Any]:
        """Вычисляет калибровочные коэффициенты и возвращает их в формате матрицы 3x3."""
        _, is_completed = self.get_calibration_status()
        if not is_completed:
            raise ValueError("Невозможно выполнить расчет: собраны не все экстремумы осей.")

        bx = (self.Xmax + self.Xmin) / 2.0
        by = (self.Ymax + self.Ymin) / 2.0
        bz = (self.Zmax + self.Zmin) / 2.0

        sx = (self.Xmax - self.Xmin) / 2.0
        sy = (self.Ymax - self.Ymin) / 2.0
        sz = (self.Zmax - self.Zmin) / 2.0

        sfx = norm_value / sx if sx != 0.0 else 0.0
        sfy = norm_value / sy if sy != 0.0 else 0.0
        sfz = norm_value / sz if sz != 0.0 else 0.0

        return {
            "call_type": "AccCalibration",
            "device_number": str(device_number),
            "timestamp": datetime.now().strftime("%Y_%m_%d_%H_%M"),
            "offsets": [
                round(bx, 6),
                round(by, 6),
                round(bz, 6),
            ],
            "matrix": [
                [round(sfx, 6), 0.0, 0.0],
                [0.0, round(sfy, 6), 0.0],
                [0.0, 0.0, round(sfz, 6)],
            ],
        }
