from typing import Dict, Any, Tuple
from acc_calibration.models.filtration.filter_strategy import FilterStrategy
from acc_calibration.models.filtration.filters.median_filter import MedianFilter
from acc_calibration.models.filtration.filters.moving_average_filter import MovingAverageFilter
from acc_calibration.models.filtration.filters.savitzky_golay import SavGolFilter


class FilterFactory:
    _MAPPING = {
        "MedianFilter": MedianFilter,
        "MovingAverageFilter": MovingAverageFilter,
        "SavGolFilter": SavGolFilter,
    }

    @classmethod
    def create_from_dict(cls, config: Dict[str, Any]) -> Tuple[FilterStrategy, float]:
        """Создает объект фильтра напрямую из словаря настроек в ОЗУ."""
        sampling_rate = config.get("sampling_rate")
        if sampling_rate is None:
            raise ValueError("В конфигурации отсутствует поле 'sampling_rate'.")
        if sampling_rate <= 0:
            raise ValueError(f"Частота дискретизации должна быть больше нуля. Передано: {sampling_rate}")

        active_name = config.get("active_filter")
        if not active_name:
            raise ValueError("В конфигурации не указан 'active_filter'.")

        filter_class = cls._MAPPING.get(active_name)
        if not filter_class:
            raise ValueError(f"Неизвестный фильтр '{active_name}'. Доступные: {list(cls._MAPPING.keys())}")

        filter_params = config.get("filters", {}).get(active_name, {}).copy()

        if active_name == "SavGolFilter":
            is_auto = filter_params.pop("auto_window", False)
            if is_auto:
                filter_params["window_length"] = None
            else:
                if "window_length" not in filter_params or filter_params["window_length"] is None:
                    raise ValueError("Для ручного режима SavGolFilter необходимо указать 'window_length'.")

        filter_object = filter_class(sampling_rate=float(sampling_rate), **filter_params)
        return filter_object, float(sampling_rate)
