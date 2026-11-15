from abc import ABC, abstractmethod
import numpy as np


class FilterStrategy(ABC):
    """Абстрактный базовый класс для всех стратегий цифровой фильтрации сигналов."""

    def __init__(self):
        pass

    @abstractmethod
    def filter(self, data: np.ndarray) -> np.ndarray:
        """Абстрактный метод для фильтрации одномерного массива данных.

        Принимает и возвращает numpy.ndarray для обеспечения высокой производительности.
        """
        pass
