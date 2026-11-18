# Жизненный цикл файла сессии калибровки (`SessionFileFlow`)

Данный документ описывает все этапы создания, модификации, переименования и удаления JSON-файла сессии калибровки прибора в модуле `acc_calibration`.

---

## 1. Блок-схема переходов и операций с файлом

```mermaid


%%{init: {'flowchart': {'wrappingWidth': 1500}}}%%
flowchart TD
    Start([Запуск модуля]) --> CheckFile{Файл сессии прописан <br/>в AppSettings?}
    
    CheckFile -- Нет --> Choice{FileInfoDialog}
    CheckFile -- Да --> Read1[Чтение .json]
    
    Choice -- Выбрать --> Select[Выбор существующего .json]
    Choice -- Создать --> CreateDialog{NewCalibrationDialog}
    Choice -- "Крестик / Esc" --> End([Конец])
    
    CreateDialog -- "Ok" --> Create["<div style='white-space: nowrap; text-align: left;'><!--
                                        --><b>СОЗДАНИЕ ФАЙЛА СЕССИИ</b><br/><!--
                                        -->Имя файла: Номер устройства_текущий TimeStamp_Empty<br/><!--
                                        -->В файл пишется только fileInfo<br/><!--
                                        -->device_number: Номер устройства<br/><!--
                                        -->CreationTimeStamp: текущий TimeStamp<br/><!--
                                        -->ChangeTimeStamp: текущий TimeStamp<br/><!--
                                        -->RequiredCalibrations: 5<br/><!--
                                    --></div>"]
    CreateDialog -- "Крестик / Esc" --> Choice
    
    Select -- "Open" --> Read1
    Select -- "Крестик / Esc / Cancel" --> Choice

    Create -- "Ок" --> Read1
    Create -- "Крестик / Esc / Cancel" --> Choice
    
    
    Read1 --> IsSectionCompleted{acc.calibration.state<br/>== 'Completed'?}
    IsSectionCompleted -- Да --> Warn{CalibrationOverrideDialog<br/>Перезаписать?}
    IsSectionCompleted -- Нет --> HasCache{В файле есть<br/>intermediate_axes?}
    
    Warn -- "ОК (Перезапись)" --> IsSessionCompleted{"Сессия завершена <br/> (fileInfo.state == 'Completed')?"}
    Warn -- "Сменить файл"  --> Choice
    Warn -- "Крестик / Esc" --> End
    
    IsSessionCompleted -- Да --> NewCoppySession["<div style='white-space: nowrap; text-align: left;'><!--
                                                --> Удаление пути к файлу сессии в AppSettings <br/>
                                                --><b>СОЗДАНИЕ КОПИИ ТЕКУЩЕГО ФАЙЛА СЕССИИ</b><br/><!--
                                                -->Имя файла копии: изменяем_текущий TimeStamp<br/><!--
                                                -->Удаляется секция 'acc'<br/><!--
                                                -->В fileInfo меняем:<br/><!--
                                                -->CreationTimeStamp: текущий TimeStamp<br/><!--
                                                -->ChangeTimeStamp: текущий TimeStamp<!--
                                                --> Установка пути к файлу копии сессии в AppSettings <br/>
                                            --></div>"] --> PlotWindow

    IsSessionCompleted -- Нет --> OtherSectionCheck{"Есть другие секции в файле?"}
    
    OtherSectionCheck -- Да --> Recalibrate["<div style='white-space: nowrap; text-align: left;'><!--
                                                --><b>ИЗМЕНЕНИЕ ФАЙЛА СЕССИИ</b><br/><!--
                                                -->Имя файла: без изменений<br/><!--
                                                -->Удаляется секция 'acc'<br/><!--
                                                -->В fileInfo меняем:<br/><!--
                                                -->ChangeTimeStamp: текущий TimeStamp<!--
                                            --></div>"] --> PlotWindow
    OtherSectionCheck -- Нет --> NewSession["<div style='white-space: nowrap; text-align: left;'><!--
                                                --> Запомнили номер устройства из текущего файла сессии</b><br/><!--
                                                --> Удаление пути к файлу сессии в AppSettings <br/>
                                                --><b>УДАЛЕНИЕ ТЕКУЩЕГО ФАЙЛА СЕССИИ</b><br/><!--
                                                --><b>СОЗДАНИЕ НОВОГО ФАЙЛА СЕССИИ</b><br/><!--
                                                -->Имя нового файла = Номер устройства_текущий TimeStamp<br/><!--
                                                -- fileInfo:<br/><!--
                                                -->device_number: Номер устройства<br/><!--
                                                -->CreationTimeStamp: текущий TimeStamp<br/><!--
                                                -->ChangeTimeStamp: текущий TimeStamp<!--
                                                --> Установка пути к новому файлу сессии в AppSettings <br/>
                                            --></div>"] --> PlotWindow
                                            
    HasCache -- Нет --> PlotWindow
    HasCache -- Да --> InterStart["IntermediateDialog<br/>(is_current_session=False)"]

    InterStart -- "Сменить файл" --> Choice
    InterStart -- "Сбросить все" --> OtherSectionCheck
    InterStart -- "Start Calibration" --> FinalWindow
    InterStart -- "Продолжить сбор" --> PlotWindow
    

    PlotWindow["PlotView (Анализ сигнала)"] -- "Принять" --> SaveAxis["<div style='white-space: nowrap; text-align: left;'><!--
                                                                        --><b>ПЕРЕЗАПИСЬ / ПЕРЕИМЕНОВАНИЕ</b><br/><!--
                                                                        -->save_intermediate_axis()<br/><!--
                                                                        -->Создается секция 'acc' если ее не было <br/><!--
                                                                        -->Добавляется ось (Xmax и т.д.)<br/><!--
                                                                        -->update_session_file()<!--
                                                                        -->Имя файла: удаляем _Empty если есть <br/><!--
                                                                    --></div>"]
    PlotWindow -- "Отмена / Крестик" --> CleanupCheck["check_and_cleanup_empty_file()"]

    CleanupCheck --> IsEmpty{Кроме fileInfo<br/>остались данные?}
    IIsEmpty -- Нет --> DeleteFile["<div style='white-space: nowrap; text-align: left;'><!--
                                        --><b>УДАЛЕНИЕ ФАЙЛА С ДИСКА</b><br/><!--
                                        -->remove_file()<br/><!--
                                        -->Путь в AppSettings = ''<!--
                                    --></div>"] --> End([Конец])
    InterStart -- "Крестик" -->End
    IsEmpty -- Да --> End

    SaveAxis --> InterCurr["IntermediateDialog<br/>(is_current_session=True)"]
    InterCurr -- "Сбросить текущий" --> ResetOne["<div style='white-space: nowrap; text-align: left;'><!--
                                                    --><b>ПЕРЕЗАПИСЬ / ПЕРЕИМЕНОВАНИЕ</b><br/><!--
                                                    -->Удаляется 1 ось из 'acc'<br/><!--
                                                    -->(если осей 0 -> удаляется секция 'acc')<br/><!--
                                                    -->update_session_file()<!--
                                                --></div>"] --> InterCurr
    InterCurr -- "Start Calibration" --> FinalWindow
    InterCurr -- "Продолжить / Крестик" --> End

    FinalWindow{FinalReportDialog} -- "Продолжить сбор" --> End
    FinalWindow -- "Завершить калибровку" --> SaveFinal["<div style='white-space: nowrap; text-align: left;'><!--
                                                            --><b>ФИНАЛИЗАЦИЯ / ПЕРЕИМЕНОВАНИЕ</b><br/><!--
                                                            -->save_final_calibration_matrix()<br/><!--
                                                            -->acc.state = 'Completed'<br/><!--
                                                            -->Запись offsets и matrix<br/><!--
                                                            -->Путь в AppSettings = ''<!--
                                                        --></div>"]

    SaveFinal --> MetaCheck{Выполнено >=<br/>calibrations_count<br/>модулей прибора?}
    MetaCheck -- Да --> TxtReport["<div style='white-space: nowrap; text-align: left;'><!--
                                        --><b>ФИНАЛИЗАЦИЯ + TXT ОТЧЕТ</b><br/><!--
                                        -->fileInfo.state = 'Completed'<br/><!--
                                        -->Генерация _report_.txt<br/><!--
                                        -->SessionFinishDialog<!--
                                    --></div>"] --> End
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
