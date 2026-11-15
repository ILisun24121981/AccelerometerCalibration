import numpy as np
from scipy.signal import savgol_filter
from acc_calibration.models.filtration.filter_strategy import FilterStrategy


class SavGolFilter(FilterStrategy):
    """Стратегия адаптивной фильтрации Савицкого-Голея."""

    def __init__(
        self,
        sampling_rate: float,
        polyorder: int = 3,
        window_length: int = None,
        energy_threshold: float = 0.95,
        mode: str = "mirror",
    ):
        super().__init__()
        self.sampling_rate = sampling_rate
        self.polyorder = polyorder
        self.energy_threshold = energy_threshold
        self.mode = mode
        self.window_length = window_length
        self._is_auto_mode = window_length is None

    def set_fixed_window(self, window_length: int) -> None:
        if window_length % 2 == 0 or window_length <= self.polyorder:
            raise ValueError(f"Окно должно быть нечетным и больше степени полинома ({self.polyorder})")
        self.window_length = window_length
        self._is_auto_mode = False

    def set_auto_mode(self, energy_threshold: float = None) -> None:
        if energy_threshold is not None:
            self.energy_threshold = energy_threshold
        self.window_length = None
        self._is_auto_mode = True

    def auto_determine_window(self, data: np.ndarray, max_cutoff_freq: float = 0.5) -> int:
        fft_vals = np.fft.rfft(data)
        fft_freqs = np.fft.rfftfreq(len(data), d=1.0 / self.sampling_rate)

        power_spectrum = np.abs(fft_vals) ** 2
        cumulative_power = np.cumsum(power_spectrum)
        total_power = cumulative_power[-1]

        if total_power == 0:
            raise ValueError("Массив данных содержит только нули.")

        cutoff_idx = np.where(cumulative_power[1:] >= total_power * self.energy_threshold)[0]
        cutoff_freq = fft_freqs[cutoff_idx[0] + 1] if len(cutoff_idx) > 0 else fft_freqs[-1]
        cutoff_freq = max(min(cutoff_freq, max_cutoff_freq), 0.01)

        window_seconds = 0.5 / cutoff_freq
        points = int(window_seconds * self.sampling_rate)

        if points % 2 == 0:
            points += 1

        min_allowed_points = self.polyorder + 2
        if min_allowed_points % 2 == 0:
            min_allowed_points += 1

        self.window_length = max(points, min_allowed_points)
        return self.window_length

    def filter(self, data: np.ndarray) -> np.ndarray:
        if self._is_auto_mode:
            self.auto_determine_window(data)

        current_window = self.window_length
        if len(data) < current_window:
            current_window = len(data) if len(data) % 2 != 0 else len(data) - 1
            if current_window <= self.polyorder:
                raise ValueError(f"Длина массива слишком мала для степени {self.polyorder}")

        return savgol_filter(data, window_length=current_window, polyorder=self.polyorder, mode=self.mode)
