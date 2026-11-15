import numpy as np
from acc_calibration.models.filtration.filter_strategy import FilterStrategy


class FilterContext:
    def __init__(self, strategy: FilterStrategy = None):
        self._strategy = strategy
        self.search_mode = "max"  # По умолчанию ищем максимум ("min" или "max")

    @property
    def strategy(self) -> FilterStrategy:
        return self._strategy

    @strategy.setter
    def strategy(self, strategy: FilterStrategy) -> None:
        if not isinstance(strategy, FilterStrategy):
            raise TypeError("Стратегия должна наследоваться от FilterStrategy")
        self._strategy = strategy

    def determine_search_mode(self, raw_data: np.ndarray, range_min: float, range_max: float) -> str:
        """
        Вычисляет медиану всего сырого массива. Проверяет, к какому пределу
        диапазона (range_min или range_max) она ближе, и выставляет режим поиска.
        """
        if len(raw_data) == 0:
            self.search_mode = "max"
            return self.search_mode

        total_median = np.median(raw_data)

        dist_to_min = abs(total_median - range_min)
        dist_to_max = abs(total_median - range_max)

        if dist_to_min < dist_to_max:
            self.search_mode = "min"  # Ближе к нижней границе -> ищем минимум
        else:
            self.search_mode = "max"  # Ближе к верхней границе -> ищем максимум

        return self.search_mode

    def process_data(self, data: np.ndarray) -> dict:
        if self._strategy is None:
            raise ValueError("Стратегия фильтрации не задана.")

        clean_data = self._strategy.filter(data)
        window_len = getattr(self._strategy, "window_length", "N/A")

        if self.search_mode == "min":
            ext_idx = np.argmin(clean_data)
        else:
            ext_idx = np.argmax(clean_data)

        return {
            "filter_name": self._strategy.__class__.__name__,
            "window_length": window_len,
            "clean_data": clean_data,
            "max_idx": ext_idx,
            "max_value": clean_data[ext_idx],
        }
