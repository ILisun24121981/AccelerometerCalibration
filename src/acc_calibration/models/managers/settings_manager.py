import json
import os
import logging
from pathlib import Path
from typing import Dict, Any
from acc_calibration.views.logic.errors import ManagersErrors


class SettingsManager:
    """Менеджер для управления глобальными настройками приложения и конфигурациями калибровки."""

    def __init__(self, parent=None):
        if Path.home().joinpath("AppData/Roaming").exists():
            base_app_data = Path.home() / "AppData" / "Roaming"
        else:
            env_xdg = os.environ.get("XDG_CONFIG_HOME")
            base_app_data = Path(env_xdg) if env_xdg else Path.home() / ".config"

        self.root_module_dir = base_app_data / "RssCalibrationSettings"
        try:
            self.root_module_dir.mkdir(parents=True, exist_ok=True)
            logging.info(f"📁 Папка настроек RssCalibrationSettings готова: {self.root_module_dir}")
        except Exception as e:
            dialog = ManagersErrors(f"Инициализация папки настроек ({self.root_module_dir})", str(e), parent)
            dialog.exec()
            raise RuntimeError(f"Критический сбой инициализации среды: {str(e)}")

        self.calibration_settings_path = self.root_module_dir / "AccCalibrationSettings.json"
        self.app_settings_path = self.root_module_dir / "AppSettings.json"

        self.default_result_dir = base_app_data / "RssCalibrationFiles"
        self.base_result_dir = self.default_result_dir

        self.current_lang = "English"
        self.norm_value = 1000.0
        self.calibration_file_path = Path("")

        self.ensure_default_files(parent)
        self.load_settings(parent)

    def validate_environment(self) -> bool:
        """Проверяет физическое существование файлов конфигурации."""
        return (
            self.app_settings_path.is_file()
            and self.app_settings_path.stat().st_size > 0
            and self.calibration_settings_path.is_file()
            and self.calibration_settings_path.stat().st_size > 0
        )

    def load_settings(self, parent=None) -> None:
        """Безопасно загружает настройки, гарантируя инициализацию полей."""
        if not self.app_settings_path.is_file():
            return
        try:
            with open(self.app_settings_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            lang = data.get("Language", "English")
            self.current_lang = "English" if lang == "Eng" else lang

            res_dir = data.get("Calibration result folder", "")
            self.base_result_dir = Path(res_dir).resolve() if res_dir else self.default_result_dir
            self.norm_value = float(data.get("Norm Value", 1000.0))

            raw_path = data.get("Last Calibration File Path", "")
            if raw_path:
                abs_raw_path = Path(raw_path).resolve()
                if not abs_raw_path.is_file():
                    self.calibration_file_path = Path("")
                    self.save_setting("Last Calibration File Path", "", parent)
                else:
                    self.calibration_file_path = abs_raw_path
            else:
                self.calibration_file_path = Path("")

            if self.base_result_dir.is_absolute():
                try:
                    self.base_result_dir.mkdir(parents=True, exist_ok=True)
                    logging.info(f"📁 Папка результатов RssCalibrationFiles готова: {self.base_result_dir}")
                except Exception as e:
                    dialog = ManagersErrors(f"Создание директории результатов ({self.base_result_dir})", str(e), parent)
                    dialog.exec()
                    raise RuntimeError(f"Ошибка папки результатов: {str(e)}")

            logging.info("⚙️ Глобальные настройки AppSettings.json успешно применены.")
        except Exception as e:
            self.calibration_file_path = Path("")
            dialog = ManagersErrors("Парсинг файла глобальных настроек приложения (AppSettings.json)", str(e), parent)
            dialog.exec()
            raise RuntimeError(f"Критическая ошибка конфигурации: {str(e)}")
    def save_setting(self, key: str, value: Any, parent=None) -> None:
        """Атомарно сохраняет или обновляет конкретный ключ в файле настроек."""
        try:
            data = {}
            if self.app_settings_path.is_file():
                with open(self.app_settings_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

            data[key] = str(value) if isinstance(value, Path) else value

            tmp_path = self.app_settings_path.with_suffix(".json.tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            tmp_path.replace(self.app_settings_path)

            logging.info(f"🔧 Параметр '{key}' успешно сохранен в AppSettings.json")
        except Exception as e:
            dialog = ManagersErrors(f"Сохранение параметра '{key}' в AppSettings.json", str(e), parent)
            dialog.exec()
            raise RuntimeError(f"Критическая ошибка сохранения параметра: {str(e)}")

    def save_norm_value(self, value: float, parent=None) -> None:
        """Синхронизирует значение физической нормы для последующего считывания."""
        self.norm_value = value
        self.save_setting("Norm Value", value, parent)

        if self.calibration_settings_path.is_file():
            try:
                with open(self.calibration_settings_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                data["Norm Value"] = value

                tmp_path = self.calibration_settings_path.with_suffix(".json.tmp")
                with open(tmp_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                tmp_path.replace(self.calibration_settings_path)

                logging.info(f"📊 Физическая норма ({value}) обновлена в AccCalibrationSettings.json")
            except Exception as e:
                dialog = ManagersErrors("Обновление нормы физического значения в AccCalibrationSettings.json", str(e), parent)
                dialog.exec()
                raise RuntimeError(f"Критическая ошибка сохранения нормы: {str(e)}")

    def load_calibration_settings(self) -> Dict[str, Any]:
        """Загружает текущую рабочую конфигурацию настроек калибровки."""
        if self.calibration_settings_path.is_file():
            try:
                with open(self.calibration_settings_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                logging.info("⚙️ Конфигурация калибровок (AccCalibrationSettings.json) успешно загружена.")
                return data
            except Exception:
                pass
        return {}

    def save_calibration_settings(self, current_settings: Dict[str, Any], parent=None) -> None:
        """Сохраняет текущую конфигурацию настроек калибровки на диск."""
        try:
            tmp_path = self.calibration_settings_path.with_suffix(".json.tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(current_settings, f, indent=2, ensure_ascii=False)
            tmp_path.replace(self.calibration_settings_path)
            logging.info("📝 Текущие конфигурации калибровок записаны в AccCalibrationSettings.json")
        except Exception as e:
            dialog = ManagersErrors("Сохранение конфигурации в AccCalibrationSettings.json", str(e), parent)
            dialog.exec()
            raise RuntimeError(f"Критическая ошибка сохранения конфигурации калибровки: {str(e)}")

    def ensure_default_files(self, parent=None) -> None:
        """Создает базовую структуру каталогов и дефолтные JSON при их отсутствии."""
        try:
            self.root_module_dir.mkdir(parents=True, exist_ok=True)
            self.default_result_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            dialog = ManagersErrors("Создание дефолтных директорий конфигурации", str(e), parent)
            dialog.exec()
            raise RuntimeError(f"Ошибка создания дефолтных каталогов: {str(e)}")

        if not self.app_settings_path.is_file() or self.app_settings_path.stat().st_size == 0:
            default_settings = {
                "Language": "English",
                "Calibration result folder": str(self.default_result_dir),
                "Norm Value": 1000.0,
                "Last Calibration File Path": "",
            }
            try:
                with open(self.app_settings_path, "w", encoding="utf-8") as f:
                    json.dump(default_settings, f, indent=2)
                logging.info("🌟 Создан новый дефолтный файл AppSettings.json")
            except Exception:
                pass

        if not self.calibration_settings_path.is_file() or self.calibration_settings_path.stat().st_size == 0:
            default_calibration_config = {
                "sampling_rate": 100.0,
                "active_filter": "MedianFilter",
                "Norm Value": 1000.0,
                "description": "Рабочая конфигурация обработки сигналов акселерометра и калибровочных констант.",
                "measurement_ranges": {
                    "X": {"min": -1000, "max": 1000},
                    "Y": {"min": -1000, "max": 1000},
                    "Z": {"min": -1000, "max": 1000},
                },
                "filters": {
                    "MedianFilter": {"window_length": 99},
                    "MovingAverageFilter": {"window_length": 1000},
                    "SavGolFilter": {
                        "auto_window": False,
                        "energy_threshold": 0.95,
                        "polyorder": 3,
                        "window_length": 751,
                        "mode": "mirror",
                    },
                },
            }
            try:
                with open(self.calibration_settings_path, "w", encoding="utf-8") as f:
                    json.dump(default_calibration_config, f, indent=2, ensure_ascii=False)
                logging.info("🌟 Создан новый дефолтный файл AccCalibrationSettings.json")
            except Exception:
                pass
