import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from acc_calibration.models.managers.settings_manager import SettingsManager
from acc_calibration.models.managers.calibration_file_manager import CalibrationFileManager
from acc_calibration.views.logic.errors import ManagersErrors


class CalibrationSessionManager:
    """Управляет бизнес-логикой выполнения калибровочных сессий прибора."""

    def __init__(self, settings: SettingsManager, file_manager: CalibrationFileManager):
        self.settings = settings
        self.io = file_manager

    def create_new_calibration_file(self, device_number: str, parent=None) -> Path:
        """Инициализирует новый файл сессии для нового прибора, записывая только заголовок."""
        folder_time = datetime.now().strftime("%Y_%m_%d_%H_%M")
        filename = f"{device_number}_calibration_{folder_time}.json"
        target_path = self.settings.base_result_dir / filename

        base_struct = {
            "fileInfo": {
                "device_number": str(device_number),
                "changeTimeStamp": folder_time,
                "calibrations_count": "5",
                "state": "Uncompleted",
            }
        }

        self.io.safe_write_json(target_path, base_struct, parent)
        self.settings.calibration_file_path = target_path
        self.settings.save_setting("Last Calibration File Path", target_path, parent)

        return target_path

    def update_session_file(self, data: Dict[str, Any], parent=None) -> None:
        """Модифицирует файл текущей сессии с автогенерацией нового таймстемпа и переименованием."""
        new_timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M")
        if "fileInfo" in data:
            data["fileInfo"]["changeTimeStamp"] = new_timestamp

        dev_num = data.get("fileInfo", {}).get("device_number", "unknown")
        new_filename = f"{dev_num}_calibration_{new_timestamp}.json"
        new_file_path = self.settings.calibration_file_path.parent / new_filename

        if self.io.safe_write_json(new_file_path, data, parent):
            if self.settings.calibration_file_path != new_file_path:
                self.io.remove_file(self.settings.calibration_file_path, parent)

            self.settings.calibration_file_path = new_file_path
            self.settings.save_setting("Last Calibration File Path", new_file_path, parent)

    def save_intermediate_axis(
        self,
        target_name: str,
        result_dict: Dict[str, Any],
        current_calibration_settings: Dict[str, Any],
        parent=None,
    ) -> None:
        """Фиксирует промежуточные данные калибровки конкретной оси, сохраняя текущие настройки."""
        self.settings.save_calibration_settings(current_calibration_settings, parent)

        file_data = self.io.read_json(self.settings.calibration_file_path, parent)
        if not file_data:
            file_data = {
                "fileInfo": {
                    "device_number": "restored",
                    "changeTimeStamp": datetime.now().strftime("%Y_%m_%d_%H_%M"),
                    "calibrations_count": "5",
                    "state": "Uncompleted",
                }
            }

        axis_meta = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "extreme_value": float(result_dict.get("max_value", 0.0)),
        }

        if "acc" not in file_data:
            file_data["acc"] = {}
        if "calibration" not in file_data["acc"]:
            file_data["acc"]["calibration"] = {
                "state": "Uncompleted",
                "intermediate_axes": {},
            }

        file_data["acc"]["calibration"]["state"] = "Uncompleted"
        file_data["acc"]["calibration"]["intermediate_axes"][target_name] = axis_meta

        self.update_session_file(file_data, parent)
    def check_and_cleanup_empty_file(self, parent=None) -> None:
        """Проверяет файл. Если в файле не осталось других секций, кроме 'fileInfo', файл удаляется с диска."""
        path = self.settings.calibration_file_path
        if not path or not path.is_file():
            return

        file_data = self.io.read_json(path, parent)

        acc_sect = file_data.get("acc", {})
        calib_sect = acc_sect.get("calibration", {}) if isinstance(acc_sect, dict) else {}
        points = calib_sect.get("intermediate_axes", {}) if isinstance(calib_sect, dict) else {}

        if not points and "acc" in file_data:
            del file_data["acc"]

        remaining_keys = set(file_data.keys())
        remaining_keys.discard("fileInfo")

        if not remaining_keys:
            self.io.remove_file(path, parent)
            self.settings.calibration_file_path = Path("")
            self.settings.save_setting("Last Calibration File Path", "", parent)
            print(f"🧹 Файл сессии {path.name} удален, так как в нем нет данных калибровки.")
        else:
            self.update_session_file(file_data, parent)

    def count_completed_states(self, data: Any, is_root: bool = True) -> int:
        """Рекурсивно вычисляет количество успешно выполненных калибровочных модулей по всему прибору."""
        count = 0
        if isinstance(data, dict):
            for k, v in data.items():
                if k == "state" and v == "Completed" and not is_root:
                    count += 1
                else:
                    count += self.count_completed_states(v, is_root=False)
        elif isinstance(data, list):
            for item in data:
                count += self.count_completed_states(item, is_root=False)
        return count

    def check_meta_session_status(self, parent=None) -> bool:
        """Проверяет общую готовность всего прибора на основе лимита калибровок."""
        path = self.settings.calibration_file_path
        if not path or not path.is_file():
            return False

        file_data = self.io.read_json(path, parent)
        try:
            target_limit = int(file_data.get("fileInfo", {}).get("calibrations_count", "5"))
        except (ValueError, TypeError):
            target_limit = 5

        return self.count_completed_states(file_data, is_root=True) >= target_limit

    def save_final_calibration_matrix(self, matrix_data: Dict[str, Any], parent=None) -> None:
        """Интегрирует калибровочную матрицу в файл сессии и проверяет готовность всей сессии прибора."""
        file_data = self.io.read_json(self.settings.calibration_file_path, parent)

        file_data.setdefault("acc", {}).setdefault("calibration", {})
        file_data["acc"]["calibration"]["state"] = "Completed"
        file_data["acc"]["calibration"]["Result"] = matrix_data
        file_data["acc"]["calibration"]["norm_value_at_calibration"] = self.settings.norm_value

        self.update_session_file(file_data, parent)

        if self.check_meta_session_status(parent):
            file_data = self.io.read_json(self.settings.calibration_file_path, parent)
            file_data.setdefault("fileInfo", {})["state"] = "Completed"
            self.update_session_file(file_data, parent)
            self._generate_text_report(file_data, parent)

    def _generate_text_report(self, file_data: Dict[str, Any], parent=None) -> None:
        """Внутренний изолированный метод для формирования человекочитаемого TXT-отчета."""
        txt_report_path = self.settings.calibration_file_path.with_suffix(".txt")
        if "_calibration_" in txt_report_path.name:
            txt_report_path = txt_report_path.parent / txt_report_path.name.replace("_calibration_", "_report_")

        try:
            with open(txt_report_path, "w", encoding="utf-8") as txt_f:
                txt_f.write("==================================================\n")
                txt_f.write("📊 ФИНАЛЬНЫЙ ОТЧЕТ СЕССИИ КАЛИБРОВОК ПРИБОРА\n")
                txt_f.write(f"📅 Дата генерации отчета: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                txt_f.write("==================================================\n\n")
                txt_f.write(json.dumps(file_data, indent=4, ensure_ascii=False))
            print(f"✨ Текстовый отчет сессии успешно сформирован: {txt_report_path}")
        except Exception as e:
            dialog = ManagersErrors("Генерация финального текстового отчета калибровки", str(e), parent)
            dialog.exec()
            raise RuntimeError(f"Критический сбой генерации TXT: {str(e)}")

    def reset_intermediate_axis(
        self, target_variable: Optional[str] = None, parent=None
    ) -> Dict[str, Any]:
        """Интерактивно сбрасывает конкретную ось или всю секцию 'acc', не удаляя файл и device_number.
        Возвращает обновленный словарь intermediate_axes для синхронизации памяти и UI.
        """
        file_data = self.io.read_json(self.settings.calibration_file_path, parent)
        if not file_data:
            return {}

        if "acc" in file_data:
            if target_variable:
                cached_axes = (
                    file_data.get("acc", {})
                    .get("calibration", {})
                    .get("intermediate_axes", {})
                )
                if target_variable in cached_axes:
                    del cached_axes[target_variable]
                    print(f"🧹 Ось {target_variable} успешно удалена из структуры файла сессии.")

                if not cached_axes:
                    del file_data["acc"]
            else:
                del file_data["acc"]
                print("🧹 Секция 'acc' полностью удалена из файла сессии.")

        self.update_session_file(file_data, parent)

        fresh_data = self.io.read_json(self.settings.calibration_file_path, parent)
        if not fresh_data:
            return {}

        return (
            fresh_data.get("acc", {})
            .get("calibration", {})
            .get("intermediate_axes", {})
        )
