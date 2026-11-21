import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from acc_calibration.models.managers.settings_manager import SettingsManager
from acc_calibration.models.managers.calibration_file_manager import CalibrationFileManager
from acc_calibration.views.logic.errors import ManagersErrors


class CalibrationSessionManager:
    """Управляет бизнес-логикой выполнения калибровочных сессий прибора по схеме SessionFileFlow."""

    def __init__(self, settings: SettingsManager, file_manager: CalibrationFileManager):
        self.settings = settings
        self.io = file_manager

    @staticmethod
    def _now_ts() -> str:
        return datetime.now().strftime("%Y_%m_%d_%H_%M")

    @staticmethod
    def _has_other_sections(file_data: Dict[str, Any]) -> bool:
        """Проверяет, есть ли в файле другие секции калибровок, кроме 'fileInfo' и 'acc'."""
        other_keys = set(file_data.keys()) - {"fileInfo", "acc"}
        return len(other_keys) > 0

    def create_new_calibration_file(
        self, device_number: str, is_empty: bool = True, parent=None
    ) -> Path:
        """Создает новый файл сессии (с суффиксом _Empty при первичном создании)."""
        ts = self._now_ts()
        suffix = "_Empty" if is_empty else ""
        filename = f"{device_number}_calibration_{ts}{suffix}.json"
        target_path = self.settings.base_result_dir / filename

        base_struct = {
            "fileInfo": {
                "device_number": str(device_number),
                "creation_TimeStamp": ts,
                "change_TimeStamp": ts,
                "required_Calibrations_Number": "5",
                "state": "Uncompleted",
            }
        }

        self.io.safe_write_json(target_path, base_struct, parent)
        self.settings.calibration_file_path = target_path
        self.settings.save_setting("Last Calibration File Path", target_path, parent)
        return target_path

    def update_session_file(self, data: Dict[str, Any], parent=None) -> None:
        """Обновляет change_TimeStamp внутри fileInfo и сохраняет файл (удаляя _Empty при наличии данных)."""
        ts = self._now_ts()
        if "fileInfo" in data:
            data["fileInfo"]["change_TimeStamp"] = ts

        current_path = self.settings.calibration_file_path
        has_data = bool(set(data.keys()) - {"fileInfo"})

        if has_data and current_path.stem.endswith("_Empty"):
            new_stem = current_path.stem[: -len("_Empty")]
            target_path = current_path.with_name(f"{new_stem}{current_path.suffix}")
            if self.io.safe_write_json(target_path, data, parent):
                if current_path != target_path:
                    self.io.remove_file(current_path, parent)
                self.settings.calibration_file_path = target_path
                self.settings.save_setting("Last Calibration File Path", target_path, parent)
        else:
            self.io.safe_write_json(current_path, data, parent)

    def prepare_recalibration_branch(self, parent=None) -> Dict[str, Any]:
        """Реализует ветвление при перезаписи завершенной секции или нажатии 'Сбросить все':
        1. Если fileInfo.state == 'Completed' -> создается копия файла с новым timestamp, без 'acc'.
        2. Если сессия не завершена и есть другие секции -> имя файла не меняется, удаляется 'acc'.
        3. Если других секций нет -> текущий файл удаляется, создается новый с текущим timestamp.
        """
        current_path = self.settings.calibration_file_path
        file_data = self.io.read_json(current_path, parent)
        file_info = file_data.get("fileInfo", {})
        dev_num = file_info.get("device_number", "unknown")
        is_session_completed = file_info.get("state") == "Completed"
        ts = self._now_ts()

        # Ветка 1: Вся сессия прибора завершена -> создаем копию файла с новым TimeStamp без 'acc'
        if is_session_completed:
            self.settings.save_setting("Last Calibration File Path", "", parent)
            copy_data = json.loads(json.dumps(file_data))
            copy_data.pop("acc", None)
            copy_data.setdefault("fileInfo", {})
            copy_data["fileInfo"]["creation_TimeStamp"] = ts
            copy_data["fileInfo"]["change_TimeStamp"] = ts
            copy_data["fileInfo"]["state"] = "Uncompleted"

            new_path = current_path.parent / f"{dev_num}_calibration_{ts}.json"
            self.io.safe_write_json(new_path, copy_data, parent)
            self.settings.calibration_file_path = new_path
            self.settings.save_setting("Last Calibration File Path", new_path, parent)
            print(f"📄 Создана копия завершенной сессии: {new_path.name}")
            return copy_data

        # Ветка 2: Сессия не завершена, но есть другие секции -> меняем текущий файл без переименования
        if self._has_other_sections(file_data):
            file_data.pop("acc", None)
            file_data.setdefault("fileInfo", {})["change_TimeStamp"] = ts
            self.io.safe_write_json(current_path, file_data, parent)
            print(f"🧹 Секция 'acc' удалена из многомодульного файла {current_path.name}")
            return file_data

        # Ветка 3: Других секций нет -> удаляем текущий файл и создаем новый
        self.settings.save_setting("Last Calibration File Path", "", parent)
        self.io.remove_file(current_path, parent)
        new_path = self.create_new_calibration_file(dev_num, is_empty=False, parent=parent)
        print(f"🆕 Пересоздан чистый файл сессии: {new_path.name}")
        return self.io.read_json(new_path, parent)
    def save_intermediate_axis(
        self,
        target_name: str,
        result_dict: Dict[str, Any],
        current_calibration_settings: Dict[str, Any],
        parent=None,
    ) -> None:
        """Фиксирует промежуточные данные оси, создавая секцию 'acc' при необходимости и убирая '_Empty'."""
        self.settings.save_calibration_settings(current_calibration_settings, parent)

        file_data = self.io.read_json(self.settings.calibration_file_path, parent)
        if not file_data:
            ts = self._now_ts()
            file_data = {
                "fileInfo": {
                    "device_number": "restored",
                    "creation_TimeStamp": ts,
                    "change_TimeStamp": ts,
                    "required_Calibrations_Number": "5",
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

    def reset_single_intermediate_axis(self, target_variable: str, parent=None) -> Dict[str, Any]:
        """Удаляет 1 ось из 'acc' (для кнопки 'Сбросить текущий'). Если осей 0 -> удаляет секцию 'acc'."""
        file_data = self.io.read_json(self.settings.calibration_file_path, parent)
        if not file_data:
            return {}

        if "acc" in file_data:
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

        self.update_session_file(file_data, parent)

        fresh_data = self.io.read_json(self.settings.calibration_file_path, parent)
        if not fresh_data:
            return {}
        return fresh_data.get("acc", {}).get("calibration", {}).get("intermediate_axes", {})

    def check_and_cleanup_empty_file(self, parent=None) -> None:
        """При отмене/закрытии PlotView: если кроме fileInfo нет данных -> удаляет файл и чистит AppSettings."""
        path = self.settings.calibration_file_path
        if not path or not path.is_file():
            return

        file_data = self.io.read_json(path, parent)

        acc_sect = file_data.get("acc", {})
        calib_sect = acc_sect.get("calibration", {}) if isinstance(acc_sect, dict) else {}
        points = calib_sect.get("intermediate_axes", {}) if isinstance(calib_sect, dict) else {}

        if not points and "acc" in file_data:
            del file_data["acc"]

        remaining_keys = set(file_data.keys()) - {"fileInfo"}
        if not remaining_keys:
            self.io.remove_file(path, parent)
            self.settings.calibration_file_path = Path("")
            self.settings.save_setting("Last Calibration File Path", "", parent)
            print(f"🧹 Файл сессии {path.name} удален, так как в нем нет данных калибровки.")
        else:
            self.update_session_file(file_data, parent)

    def count_completed_states(self, data: Any, is_root: bool = True) -> int:
        """Рекурсивно вычисляет количество завершенных калибровочных модулей по всему прибору."""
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
        """Проверяет общую готовность всего прибора на основе лимита required_Calibrations_Number."""
        path = self.settings.calibration_file_path
        if not path or not path.is_file():
            return False

        file_data = self.io.read_json(path, parent)
        file_info = file_data.get("fileInfo", {})
        raw_limit = file_info.get("required_Calibrations_Number", "5")
        try:
            target_limit = int(raw_limit)
        except (ValueError, TypeError):
            target_limit = 5

        return self.count_completed_states(file_data, is_root=True) >= target_limit

    def save_final_calibration_matrix(self, matrix_data: Dict[str, Any], parent=None) -> None:
        """Финализирует матрицу акселерометра и проверяет готовность всей сессии прибора."""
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
        """Формирует человекочитаемый TXT-отчет при завершении всех калибровок прибора."""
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
