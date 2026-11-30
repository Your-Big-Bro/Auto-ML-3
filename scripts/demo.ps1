<#
    Демонстрация работы проекта: запуск и остановка всего пайплайна.

    Использование:
        .\demo.ps1 -Action status   — что сейчас запущено и что посчитано
        .\demo.ps1 -Action start    — весь пайплайн (этапы 0-4), ~7 минут
        .\demo.ps1 -Action start -Mode quick  — только модель и графики, ~2 минуты
        .\demo.ps1 -Action stop     — остановить Spark и очистить временные файлы
        .\demo.ps1 -Action clean    — удалить результаты расчётов (для показа «с нуля»)

    Можно запускать двойным кликом: demo-start.cmd / demo-stop.cmd.
#>
param(
    [ValidateSet('status', 'start', 'stop', 'clean')]
    [string]$Action = 'status',
    [ValidateSet('full', 'quick')]
    [string]$Mode = 'full'
)

$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Cache = Join-Path (Split-Path -Parent $Root) 'cache'
$LogDir = Join-Path $Cache 'demo-logs'
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$Python = 'C:\Users\Dimanowski\AppData\Local\Programs\Python\Python313\python.exe'
# для DOCX/PPTX нужен Python из комплекта DSH (в нём есть python-docx и python-pptx)
$PythonDocs = 'C:\Users\Dimanowski\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$SparkJdk = Join-Path $Cache 'jdk17'

function Write-Step($text, $color = 'Gray') {
    Write-Host ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $text) -ForegroundColor $color
}

function Get-SparkProcesses {
    Get-Process -Name java -ErrorAction SilentlyContinue | Where-Object {
        try { $_.Path -like "$SparkJdk*" } catch { $false }
    }
}

function Show-Status {
    Write-Host ''
    Write-Host '=== Состояние проекта ===' -ForegroundColor Green
    $spark = @(Get-SparkProcesses)
    if ($spark.Count -gt 0) {
        Write-Host ("Spark: запущен, процессов java: {0}" -f $spark.Count) -ForegroundColor Yellow
    } else {
        Write-Host 'Spark: не запущен' -ForegroundColor Gray
    }

    $checks = [ordered]@{
        'данные (dataset\data.csv)'      = Join-Path $Root 'dataset\data.csv'
        'профиль (artifacts\profile.json)' = Join-Path $Root 'artifacts\profile.json'
        'bronze (Parquet по датам)'       = Join-Path $Root 'lake\bronze\cats_parquet_by_date'
        'silver (признаки)'               = Join-Path $Root 'lake\silver\cats_features'
        'метрики (stage4_metrics.json)'   = Join-Path $Root 'artifacts\stage4_metrics.json'
        'отчёт DOCX'                      = Join-Path $Root 'Отчет_Автоматизация_МО.docx'
        'презентация PPTX'                = Join-Path $Root 'Презентация_Автоматизация_МО.pptx'
    }
    foreach ($name in $checks.Keys) {
        $path = $checks[$name]
        if (Test-Path $path) {
            if ((Get-Item $path) -is [System.IO.DirectoryInfo]) {
                $size = (Get-ChildItem $path -Recurse -File -ErrorAction SilentlyContinue |
                         Measure-Object Length -Sum).Sum / 1MB
                Write-Host ("  [да] {0,-34} {1,8:N1} МБ" -f $name, $size) -ForegroundColor Green
            } else {
                $size = (Get-Item $path).Length / 1MB
                Write-Host ("  [да] {0,-34} {1,8:N2} МБ" -f $name, $size) -ForegroundColor Green
            }
        } else {
            Write-Host ("  [нет] {0}" -f $name) -ForegroundColor DarkGray
        }
    }
    Write-Host ''
}

function Invoke-Stage($script, $title, $logFile) {
    Write-Step $title 'Cyan'
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $pyExe = if ($script -like '5*') { $PythonDocs } else { $Python }
    & $pyExe (Join-Path $Root "src\$script") 2>&1 | Out-File -FilePath $logFile -Append -Encoding utf8
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    $sw.Stop()
    if ($code -ne 0) {
        Write-Step ("ОШИБКА в {0} (код {1}), см. {2}" -f $script, $code, $logFile) 'Red'
        throw "Этап $script завершился с ошибкой"
    }
    Write-Step ("{0} — готово за {1:N0} с" -f $title, $sw.Elapsed.TotalSeconds) 'Green'
}

function Start-Pipeline($mode) {
    $logFile = Join-Path $LogDir ("run-{0}.log" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Write-Host ''
    Write-Host ("=== Запуск пайплайна ({0}) ===" -f $mode) -ForegroundColor Green
    Write-Host ("лог: {0}" -f $logFile) -ForegroundColor DarkGray

    $total = [System.Diagnostics.Stopwatch]::StartNew()
    if ($mode -eq 'full') {
        Invoke-Stage '00_profile_data.py' 'этап 0: профилирование данных' $logFile
        Invoke-Stage '01_eda_figures.py' 'этап 0: графики' $logFile
        Invoke-Stage '10_spark_check.py' 'этап 1: проверка Spark' $logFile
        Invoke-Stage '20_etl_parquet.py' 'этап 2: CSV → Parquet' $logFile
        Invoke-Stage '21_etl_figures.py' 'этап 2: графики' $logFile
        Invoke-Stage '30_features.py' 'этап 3: признаки' $logFile
    }
    Invoke-Stage '40_model.py' 'этап 4: модель и метрики' $logFile
    Invoke-Stage '41_model_figures.py' 'этап 4: графики' $logFile
    Invoke-Stage '43_model_compare.py' 'этап 4: сравнение детекторов' $logFile
    Invoke-Stage '42_arch_diagram.py' 'схема архитектуры' $logFile
    Invoke-Stage '50_make_report.py' 'этап 5: отчёт DOCX' $logFile
    Invoke-Stage '51_make_slides.py' 'этап 5: презентация PPTX' $logFile

    $total.Stop()
    Write-Host ''
    Write-Step ("Пайплайн завершён за {0:N1} мин" -f $total.Elapsed.TotalMinutes) 'Green'
    Show-Status
}

function Stop-Everything {
    Write-Host ''
    Write-Host '=== Остановка ===' -ForegroundColor Green
    $spark = @(Get-SparkProcesses)
    if ($spark.Count -gt 0) {
        foreach ($p in $spark) {
            try { Stop-Process -Id $p.Id -Force -ErrorAction Stop
                  Write-Step ("остановлен процесс java PID {0}" -f $p.Id) 'Yellow' } catch { }
        }
    } else {
        Write-Step 'активных процессов Spark нет' 'Gray'
    }

    $tmp = Join-Path $Cache 'tmp'
    if (Test-Path $tmp) {
        Get-ChildItem $tmp -Force -ErrorAction SilentlyContinue | Where-Object {
            $_.Name -like 'spark-*' -or $_.Name -like 'tmp*'
        } | ForEach-Object {
            try { Remove-Item $_.FullName -Recurse -Force -ErrorAction Stop } catch { }
        }
        Write-Step 'временные файлы Spark очищены' 'Gray'
    }
    Write-Step 'остановлено, результаты расчётов сохранены' 'Green'
}

function Clear-Results {
    Write-Host ''
    Write-Host '=== Очистка результатов ===' -ForegroundColor Yellow
    foreach ($rel in @('lake', 'figures')) {
        $path = Join-Path $Root $rel
        if (Test-Path $path) {
            Remove-Item $path -Recurse -Force -ErrorAction SilentlyContinue
            Write-Step ("удалено: {0}" -f $rel) 'Yellow'
        }
    }
    $art = Join-Path $Root 'artifacts'
    if (Test-Path $art) {
        Get-ChildItem $art -File | Where-Object { $_.Extension -in '.json', '.npz' } |
            Remove-Item -Force -ErrorAction SilentlyContinue
        Write-Step 'очищены артефакты расчётов (кроме исходных)' 'Yellow'
    }
    Write-Step 'готово: пайплайн можно показать «с нуля»' 'Green'
}

switch ($Action) {
    'status' { Show-Status }
    'start'  { Start-Pipeline $Mode }
    'stop'   { Stop-Everything }
    'clean'  { Clear-Results }
}
