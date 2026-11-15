import numpy as np
from acc_calibration.models.filtration.filter_strategy import FilterStrategy


class MovingAverageFilter(FilterStrategy):
    """Стратегия фильтрации скользящим средним."""

    def __init__(self, sampling_rate: float, window_length: int = 11):
        super().__init__()
        self.sampling_rate = sampling_rate
        self.window_length = 11
        self._validate_and_set_window(window_length)

    def set_window(self, window_length: int) -> None:
        self._validate_and_set_window(window_length)

    def _validate_and_set_window(self, window_length: int) -> None:
        if window_length < 3:
            window_length = 3
            print("⚠️ Размер окна скользящего среднего не может быть меньше 3. Установлено: 3")
        elif window_length % 2 == 0:
            old_val = window_length
            window_length -= 1
            if window_length < 3:
                window_length = 3
            print(f"🔄 Окно скользящего среднего исправлено со значения {old_val} на нечетное вниз: {window_length}")

        self.window_length = window_length

    def filter(self, data: np.ndarray) -> np.ndarray:
        if len(data) == 0:
            raise ValueError("Массив данных пуст.")

        current_window = min(self.window_length, len(data))
        if current_window < 1:
            current_window = 1

        kernel = np.ones(current_window) / current_window
        pad_size = current_window // 2
        padded_data = np.pad(data, pad_size, mode="edge")
        filtered_padded = np.convolve(padded_data, kernel, mode="valid")

        if len(filtered_padded) != len(data):
            return filtered_padded[: len(data)]

        return filtered_padded
