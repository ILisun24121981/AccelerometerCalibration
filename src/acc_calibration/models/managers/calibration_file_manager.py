import os
import json
import logging
from pathlib import Path
from typing import Dict, Any
from acc_calibration.views.logic.errors import ManagersErrors

logging.basicConfig(level=logging.INFO, format="%(asctime)s - [%(levelname)s] - %(message)s")


class CalibrationFileManager:
    """Компонент для безопасного атомарного чтения и записи файлов сессий калибровки."""

    @staticmethod
    def read_json(path: Path, parent=None) -> Dict[str, Any]:
        """Безопасно читает JSON-файл и завершает работу модуля при его отсутствии."""
        if not path.is_file():
            dialog = ManagersErrors(
                f"Поиск файла на диске ({path.name})",
                f"Файл по указанному пути отсутствует:\n{path}\n\nВозможно, он был удален или перемещен вручную.",
                parent,
            )
            dialog.exec()
            raise RuntimeError(f"Критическая ошибка I/O: Файл {path.name} отсутствует.")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            logging.info(f"✅ Файл успешно прочитан: {path.name}")
            return data
        except Exception as e:
            dialog = ManagersErrors(f"Чтение файла сессии ({path.name})", str(e), parent)
            dialog.exec()
            raise RuntimeError(f"Критическая ошибка парсинга JSON: {str(e)}")

    @staticmethod
    def safe_write_json(path: Path, data: Dict[str, Any], parent=None) -> bool:
        """Атомарная потокобезопасная запись JSON файла через генерацию .tmp буфера."""
        try:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                dialog = ManagersErrors(f"Создание директории для калибровок ({path.parent})", str(e), parent)
                dialog.exec()
                raise RuntimeError(f"Критическая ошибка ФС: {str(e)}")

            tmp_path = path.with_suffix(".json.tmp")

            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())

            tmp_path.replace(path)
            logging.info(f"💾 Данные успешно записаны в файл: {path.name}")
            return True

        except Exception as e:
            if "tmp_path" in locals() and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass

            dialog = ManagersErrors(f"Запись новых данных в файл сессии ({path.name})", str(e), parent)
            dialog.exec()
            raise RuntimeError(f"Критическая ошибка записи сессии: {str(e)}")

    @staticmethod
    def remove_file(path: Path, parent=None) -> None:
        """Безопасное удаление целевого файла с выводом ошибок."""
        if path and path.is_file():
            try:
                path.unlink()
                logging.info(f"🗑️ Файл успешно удален с диска: {path.name}")
            except Exception as e:
                dialog = ManagersErrors(f"Удаление пустого/сброшенного файла ({path.name})", str(e), parent)
                dialog.exec()
                raise RuntimeError(f"Критическая ошибка удаления файла: {str(e)}")
