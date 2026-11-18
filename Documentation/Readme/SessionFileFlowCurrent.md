# Жизненный цикл файла сессии калибровки (`SessionFileFlow`)

Документ детально описывает маршрутизацию вызовов между контроллерами, менеджерами сессии и диалоговыми окнами
(`Views`), а также все операции с JSON-файлом на диске.

---

## 1. Детальная схема вызовов, диалогов и файловых операций

```mermaid

flowchart TD
    Start(["<b>Точка входа:</b><br/>acc_calibration.analyze_signal()<br/>→ CalibrationController.handle_startup_session()"]) --> EnvCheck{"SettingsManager.validate_environment()<br/>Конфиги в AppData существуют?"}
    EnvCheck -- Нет --> OpenSettings["<b>Окно: SettingsDialog</b><br/>SessionWorkflowController.show_settings_dialog()<br/>Создание дефолтных JSON"] --> FileCheck
    EnvCheck -- Да --> FileCheck{"SessionWorkflowController.ensure_valid_file_workflow()<br/>Файл в Last Calibration File Path существует?"}
    FileCheck -- Да --> ReadJson["CalibrationFileManager.read_json()<br/>Чтение JSON-файла сессии"]
    FileCheck -- Нет --> FileInfoWin{"<b>Окно: FileInfoDialog</b><br/>Выбор или создание файла"}
    FileInfoWin -- " Выбрать файл " --> FileDlg["<b>Окно: QFileDialog</b><br/>SettingsManager.save_setting()<br/>Запись пути в AppSettings.json"] --> ReadJson
    FileInfoWin -- " Создать файл " --> NewCalibWin{"<b>Окно: NewCalibrationDialog</b><br/>Ввод device_number"}
    FileInfoWin -- " Крестик / Esc " --> Shutdown
    NewCalibWin -- " Создать " --> CreateEmpty["<b>СОЗДАНИЕ ФАЙЛА (_Empty)</b><br/>CalibrationSessionManager.create_new_calibration_file(is_empty=True)<br/>• Имя: &lt;dev&gt;_calibration_&lt;ts&gt;_Empty.json<br/>• Запись fileInfo (CreationTimeStamp, ChangeTimeStamp,<br/> RequiredCalibrations: 5, state: Uncompleted)<br/>• Сохранение пути в AppSettings.json"] --> ReadJson
    NewCalibWin -- " Отмена / Крестик " --> FileInfoWin
    ReadJson --> IsAccCompleted{"acc.calibration.state<br/>== 'Completed'?"}
    IsAccCompleted -- Нет --> PrepPipeline["CalibrationController._prepare_pipeline_from_file()<br/>• Calibrator.sync_from_cache()<br/>• SignalAnalysisController.prepare_pipeline()"]
    IsAccCompleted -- Да --> OverrideWin{"<b>Окно: CalibrationOverrideDialog</b><br/>SessionWorkflowController.resolve_session_file()"}
    OverrideWin -- " Сменить файл " --> ClearPath1["SettingsManager.save_setting('')<br/>Сброс пути в AppSettings.json"] --> FileInfoWin
    OverrideWin -- " Крестик / Esc " --> Shutdown
    OverrideWin -- " ОК (Перезапись) " --> RecalibBranch["CalibrationSessionManager.prepare_recalibration_branch()<br/>+ Calibrator.clear_ram()"]
    RecalibBranch --> IsMetaCompleted{"fileInfo.state<br/>== 'Completed'?"}
    IsMetaCompleted -- Да --> BranchCopy["<b>ВЕТКА 1: КОПИРОВАНИЕ ЗАВЕРШЕННОЙ СЕССИИ</b><br/>• Исходный файл не трогается<br/>• Создается копия &lt;dev&gt;_calibration_&lt;ts&gt;.json без 'acc'<br/>• Обновляются CreationTimeStamp, ChangeTimeStamp, state=Uncompleted<br/>• Новый путь пишется в AppSettings.json"] --> PrepRecalib
    IsMetaCompleted -- Нет --> HasOthers{"_has_other_sections()<br/>Есть другие секции кроме 'acc'?"}
    HasOthers -- Да --> BranchInPlace["<b>ВЕТКА 2: ОБНОВЛЕНИЕ НА МЕСТЕ</b><br/>• Имя файла не меняется<br/>• Удаляется только секция 'acc'<br/>• Обновляется fileInfo.ChangeTimeStamp"] --> PrepRecalib
    HasOthers -- Нет --> BranchRecreate["<b>ВЕТКА 3: ПЕРЕСОЗДАНИЕ ФАЙЛА</b><br/>• CalibrationFileManager.remove_file() удаляет старый файл<br/>• create_new_calibration_file(is_empty=False)<br/>• Создается чистый &lt;dev&gt;_calibration_&lt;ts&gt;.json"] --> PrepRecalib
    PrepRecalib["CalibrationController._prepare_pipeline_from_file()<br/>(status = 'recalibrated')"] --> PlotWin
    PrepPipeline --> HasCachedAxes{"В файле есть<br/>intermediate_axes?"}
    HasCachedAxes -- Нет --> PlotWin
    HasCachedAxes -- Да --> InterStart
%% ВЕТКА ГРАФИКА
    PlotWin{"<b>Окно: PlotView</b><br/>SignalAnalysisController.run_interactive_analysis()"}
    PlotWin -- " Принять результат " --> SaveAxis["<b>СОХРАНЕНИЕ ОСИ И СНЯТИЕ _Empty</b><br/>CalibrationSessionManager.save_intermediate_axis()<br/>• Запись оси в acc.calibration.intermediate_axes<br/>• update_session_file(): обновление ChangeTimeStamp,<br/> если имя оканчивалось на '_Empty' → переименование<br/> без '_Empty' + remove_file() старого '_Empty'<br/>• Calibrator.set_axis_value()"] --> InterCurr
    PlotWin -- " Отмена / Крестик " --> CleanupEmpty["<b>ПРОВЕРКА ПУСТОГО ФАЙЛА</b><br/>CalibrationSessionManager.check_and_cleanup_empty_file()<br/>• Если кроме fileInfo секций нет → remove_file()<br/> и очистка пути в AppSettings.json<br/>• Иначе → update_session_file()"] --> Shutdown
%% ВЕТКА ПРОМЕЖУТОЧНЫХ РЕЗУЛЬТАТОВ
    InterStart{"<b>Окно: IntermediateDialog</b><br/>is_current_session = False<br/>SessionWorkflowController.run_intermediate_dialog()"}
    InterCurr{"<b>Окно: IntermediateDialog</b><br/>is_current_session = True<br/>SessionWorkflowController.run_intermediate_dialog()"}
    InterCurr -- " Сбросить текущий " --> ResetOne["<b>СБРОС ОДНОЙ ОСИ</b><br/>SessionWorkflowController._handle_reset_current_axis()<br/>→ CalibrationSessionManager.reset_single_intermediate_axis()<br/>• Удаление оси (и секции 'acc', если осей 0)<br/>• update_session_file() + обновление матрицы в UI"] --> InterCurr
    InterCurr -- " Продолжить / Крестик " --> Shutdown
    InterCurr -- " Start Calibration " --> FinalWin
    InterStart -- " Сбросить все " --> ResetAll["<b>ПОЛНЫЙ СБРОС СЕКЦИИ</b><br/>_handle_reset_all_and_close() → decision = 'reset_all'"] --> RecalibBranch
    InterStart -- " Сменить файл " --> ClearPath2["Сброс пути в AppSettings.json"] --> FileInfoWin
    InterStart -- " Продолжить сбор " --> PlotWin
    InterStart -- " Крестик / Esc " --> Shutdown
    InterStart -- " Start Calibration " --> FinalWin
%% ВЕТКА ФИНАЛЬНОГО ОТЧЕТА
    FinalWin{"<b>Окно: FinalReportDialog</b><br/>SessionWorkflowController.run_final_report_flow()"}
    FinalWin -- " Продолжить сбор " --> Shutdown
    FinalWin -- " Завершить калибровку " --> SaveMatrix["<b>ФИНАЛИЗАЦИЯ МАТРИЦЫ</b><br/>• Calibrator.calculate_calibration_matrix_format()<br/>• CalibrationSessionManager.save_final_calibration_matrix()<br/> (acc.calibration.state = 'Completed', запись Result)<br/>• Calibrator.clear_ram()<br/>• <b>Окно: SaveSuccessDialog</b><br/>• Очистка Last Calibration File Path в AppSettings.json"]
    SaveMatrix --> MetaLimit{"CalibrationSessionManager.check_meta_session_status()<br/>count_completed_states() >= RequiredCalibrations?"}
    MetaLimit -- Да --> GenTxt["<b>ЗАВЕРШЕНИЕ ВСЕЙ СЕССИИ ПРИБОРА</b><br/>• fileInfo.state = 'Completed'<br/>• _generate_text_report() → &lt;dev&gt;_report_&lt;ts&gt;.txt<br/>• <b>Окно: SessionFinishDialog</b>"] --> Shutdown
    MetaLimit -- Нет --> Shutdown
    Shutdown(["<b>Завершение и очистка ОЗУ:</b><br/>finally: CalibrationController.shutdown()<br/>→ SignalAnalysisController.shutdown()<br/>→ SessionWorkflowController.shutdown()<br/>→ QApplication.processEvents() + gc.collect()"])
```

---

## 2. Сводная таблица операций с файлами по методам

| Событие в UI | Контроллер-инициатор | Метод менеджера (`CalibrationSessionManager`) | Что происходит с файлом и `AppSettings.json` |
| :--- | :--- | :--- | :--- |
| **Создание нового файла** (`NewCalibrationDialog` → «Создать») | `SessionWorkflowController.ensure_valid_file_workflow()` | `create_new_calibration_file(dev_num, is_empty=True)` | Создается `<dev>_calibration_<ts>_Empty.json` с блоком `fileInfo`. Путь записывается в `AppSettings.json`. |
| **Принятие оси на графике** (`PlotView` → «Принять результат») | `SignalAnalysisController.run_interactive_analysis()` | `save_intermediate_axis()` → `update_session_file()` | Обновляется `ChangeTimeStamp`. Если имя оканчивалось на `_Empty`, создается файл без `_Empty`, а старый `_Empty` удаляется с диска; `AppSettings.json` обновляется. |
| **Отмена на графике** (`PlotView` → «Отменить» / `X`) | `SignalAnalysisController.run_interactive_analysis()` | `check_and_cleanup_empty_file()` | Удаляется пустая секция `acc`. Если в JSON не осталось других секций кроме `fileInfo`, файл **удаляется с диска**, а путь в `AppSettings.json` очищается. |
| **Сброс текущей оси** (`IntermediateDialog` → «Сбросить текущий») | `SessionWorkflowController._handle_reset_current_axis()` | `reset_single_intermediate_axis()` → `update_session_file()` | Удаляется последняя измеренная ось (и секция `acc`, если осей больше нет). Обновляется `ChangeTimeStamp`, окно остается открытым. |
| **Перезапись `Completed` или «Сбросить все»** | `SessionWorkflowController.resolve_session_file()` / `CalibrationController._run_intermediate_loop()` | `prepare_recalibration_branch()` | **1)** `fileInfo.state == 'Completed'` → создается копия с новым `<ts>` без `acc`.<br>**2)** Есть другие секции → `acc` удаляется в текущем файле.<br>**3)** Других секций нет → старый файл удаляется и создается чистый `<dev>_calibration_<ts>.json`. |
| **Финализация модуля** (`FinalReportDialog` → «Завершить калибровку») | `SessionWorkflowController.run_final_report_flow()` | `save_final_calibration_matrix()` | Записываются `offsets` и `matrix`, `acc.calibration.state = 'Completed'`, путь в `AppSettings.json` сбрасывается. |
| **Завершение всех калибровок прибора** | `SessionWorkflowController.run_final_report_flow()` | `check_meta_session_status()` → `_generate_text_report()` | Если число завершенных модулей достигло `RequiredCalibrations`, выставляется `fileInfo.state = 'Completed'` и формируется текстовый отчет `<dev>_report_<ts>.txt`. |

---

## 3. Гарантии целостности данных и памяти

1. **Атомарность записи (`CalibrationFileManager.safe_write_json`):** Любая запись на диск выполняется во временный файл `.json.tmp` с принудительным сбросом буферов ОС (`f.flush()` + `os.fsync()`) и последующей атомарной заменой `tmp_path.replace(path)`.
2. **Каскадная очистка памяти (`CalibrationController.shutdown`):** Независимо от того, завершился ли сценарий штатно, через кнопку отмены, закрытие на крестик (`X`/`Esc`) или исключение `RuntimeError`, блок `finally` в `acc_calibration/__init__.py` гарантированно разрывает все коллбэки, удаляет C++ виджеты (`deleteLater()`) и запускает сборщик мусора `gc.collect()`.
