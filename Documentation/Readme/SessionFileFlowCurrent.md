# Жизненный цикл файла сессии калибровки (`SessionFileFlow`)

Данный документ описывает все этапы создания, модификации, переименования и удаления JSON-файла сессии калибровки прибора в модуле `acc_calibration`.

---

## 1. Блок-схема переходов и операций с файлом

```mermaid
flowchart TD
    Start([Запуск модуля]) --> CheckFile{Файл сессии<br/>существует?}
    
    CheckFile -- Нет --> Choice{FileInfoDialog}
    Choice -- Выбрать --> Select[Выбор существующего .json]
    Choice -- Создать --> Create["<b>СОЗДАНИЕ ФАЙЛА</b><br/>create_new_calibration_file()<br/>Пишется только fileInfo<br/>state: Uncompleted"]
    Select --> Read1
    Create --> Read1
    CheckFile -- Да --> Read1[Чтение .json]

    Read1 --> IsCompleted{acc.calibration.state<br/>== 'Completed'?}
    IsCompleted -- Да --> Warn{CalibrationOverrideDialog}
    Warn -- "ОК (Перезапись)" --> WipeAcc["<b>ПЕРЕЗАПИСЬ / ПЕРЕИМЕНОВАНИЕ</b><br/>Удаляется секция 'acc'<br/>update_session_file():<br/>Новый timestamp -> новый файл,<br/>старый файл УДАЛЯЕТСЯ"]
    Warn -- "Сменить файл" --> ResetPath["Зануление пути в AppSettings"] --> Choice
    Warn -- "Крестик / Esc" --> ExitQuiet([Выход без изменений])

    WipeAcc --> HasCache
    IsCompleted -- Нет --> HasCache{В файле есть<br/>intermediate_axes?}

    HasCache -- Нет --> PlotWin
    HasCache -- Да --> InterStart["IntermediateDialog<br/>(is_current_session=False)"]

    InterStart -- "Сменить файл" --> ResetPath
    InterStart -- "Сбросить все" --> ResetAll["<b>ПЕРЕЗАПИСЬ / ПЕРЕИМЕНОВАНИЕ</b><br/>Удаляется 'acc' (fileInfo цел)<br/>update_session_file()<br/>Окно остается открытым"] --> InterStart
    InterStart -- "Start Calibration" --> FinalWin
    InterStart -- "Продолжить сбор" --> PlotWin

    PlotWin["PlotView (Анализ сигнала)"] -- "Принять" --> SaveAxis["<b>ПЕРЕЗАПИСЬ / ПЕРЕИМЕНОВАНИЕ</b><br/>save_intermediate_axis()<br/>Добавляется ось (Xmax и т.д.)<br/>update_session_file()"]
    PlotWin -- "Отмена / Крестик" --> CleanupCheck["check_and_cleanup_empty_file()"]

    CleanupCheck --> IsEmpty{Кроме fileInfo<br/>остались данные?}
    IsEmpty -- Нет --> DeleteFile["<b>УДАЛЕНИЕ ФАЙЛА С ДИСКА</b><br/>remove_file()<br/>Путь в AppSettings = ''"] --> End([Конец])
    IsEmpty -- Да --> KeepFile["<b>ПЕРЕЗАПИСЬ / ПЕРЕИМЕНОВАНИЕ</b><br/>Удаляется пустая 'acc'<br/>update_session_file()"] --> End

    SaveAxis --> InterCurr["IntermediateDialog<br/>(is_current_session=True)"]
    InterCurr -- "Сбросить текущий" --> ResetOne["<b>ПЕРЕЗАПИСЬ / ПЕРЕИМЕНОВАНИЕ</b><br/>Удаляется 1 ось из 'acc'<br/>(если осей 0 -> удаляется 'acc')<br/>update_session_file()"] --> InterCurr
    InterCurr -- "Start Calibration" --> FinalWin
    InterCurr -- "Продолжить / Крестик" --> End

    FinalWin{FinalReportDialog} -- "Продолжить сбор" --> InterStart
    FinalWin -- "Завершить калибровку" --> SaveFinal["<b>ФИНАЛИЗАЦИЯ / ПЕРЕИМЕНОВАНИЕ</b><br/>save_final_calibration_matrix()<br/>acc.state = 'Completed'<br/>Запись offsets и matrix<br/>Путь в AppSettings = ''"]

    SaveFinal --> MetaCheck{Выполнено >=<br/>calibrations_count<br/>модулей прибора?}
    MetaCheck -- Да --> TxtReport["<b>ФИНАЛИЗАЦИЯ + TXT ОТЧЕТ</b><br/>fileInfo.state = 'Completed'<br/>Генерация _report_.txt<br/>SessionFinishDialog"] --> End
    MetaCheck -- Нет --> End
```

---

## 2. Ключевые правила работы с файловой системой

### 1. Атомарная запись и обновление таймстемпа (`update_session_file`)
* Любая модификация JSON-файла выполняется через временный буфер `.json.tmp` с вызовом `os.fsync()` и последующей атомарной заменой `tmp_path.replace(path)`.
* При каждом сохранении обновляется `fileInfo.changeTimeStamp` (формат `YYYY_MM_DD_HH_MM`) и перегенерируется имя файла: `<device_number>_calibration_<timestamp>.json`.
* Если новая минута наступила, создается файл с новым именем, а старый файл удаляется с диска; если операция выполнена в пределах той же минуты, файл перезаписывается атомарно.

### 2. Сценарии полного удаления файла (`remove_file`)
Физическое удаление файла сессии с диска происходит **только** в двух случаях:
1. **Замена файла при обновлении таймстемпа** внутри `update_session_file()`.
2. **Отмена калибровки на графике (`PlotView` → «Отменить калибровку» / закрытие окна):** вызывается `check_and_cleanup_empty_file()`. Если после удаления пустой секции `acc` в JSON не осталось никаких других калибровочных модулей (кроме заголовка `fileInfo`), файл удаляется с диска, а `Last Calibration File Path` в `AppSettings.json` сбрасывается.

### 3. Интерактивный сброс в `IntermediateDialog`
* **«Сбросить текущий» (`is_current_session=True`):** удаляет только текущую измеренную ось из `intermediate_axes`. Если после этого словарь осей пуст, удаляется секция `acc` целиком.
* **«Сбросить все» (`is_current_session=False`):** полностью удаляет секцию `acc`.
* **Важно:** При интерактивном сбросе сам файл сессии с диска **не удаляется** и `fileInfo.device_number` сохраняется, чтобы пользователь мог сразу продолжить сбор данных в рамках текущего прибора.

### 4. Завершение калибровки и мета-статус прибора
* При нажатии **«Завершить калибровку»** в `FinalReportDialog` записываются `offsets` и `matrix`, для модуля выставляется `"state": "Completed"`, а путь `Last Calibration File Path` в `AppSettings.json` обнуляется (чтобы следующий запуск начинался с выбора/создания нового файла).
* Если общее количество завершенных секций по всему JSON достигает лимита `fileInfo.calibrations_count` (по умолчанию `5`), весь файл получает статус `"state": "Completed"` и рядом генерируется текстовый отчет `<device_number>_report_<timestamp>.txt`.
