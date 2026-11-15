import numpy as np
from scipy.signal import medfilt
from acc_calibration.models.filtration.filter_strategy import FilterStrategy


class MedianFilter(FilterStrategy):
    """Стратегия медианной фильтрации с регулируемым размером окна."""

    def __init__(self, sampling_rate: float, window_length: int = 5):
        super().__init__()
        self.sampling_rate = sampling_rate
        self.window_length = 5
        self._validate_and_set_window(window_length)

    def set_window(self, window_length: int) -> None:
        self._validate_and_set_window(window_length)

    def _validate_and_set_window(self, window_length: int) -> None:
        if window_length < 3:
            window_length = 3
            print("⚠️ Размер окна медианного фильтра не может быть меньше 3. Установлено: 3")
        elif window_length % 2 == 0:
            old_val = window_length
            window_length -= 1
            if window_length < 3:
                window_length = 3
            print(f"🔄 Окно медианного фильтра исправлено со значения {old_val} на нечетное вниз: {window_length}")

        self.window_length = window_length

    def filter(self, data: np.ndarray) -> np.ndarray:
        if len(data) == 0:
            raise ValueError("Массив данных пуст.")

        current_window = self.window_length
        if len(data) < current_window:
            max_allowed = len(data) if len(data) % 2 != 0 else len(data) - 1
            if max_allowed < 3:
                max_allowed = 3 if len(data) >= 3 else 1
            print(f"⚠️ Окно фильтра ({current_window}) больше размера массива ({len(data)}). Для расчета временно использовано окно: {max_allowed}")
            current_window = max_allowed

        return medfilt(data, kernel_size=current_window)
