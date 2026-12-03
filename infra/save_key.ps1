<#
    Сохраняет статический ключ доступа сервисного аккаунта в cache\yc-key.json.

    Значения вставляются в консоль (Ctrl+V), в файл чата и переписки не попадают.
    Скрипт проверяет длины, обрезает случайные пробелы и пишет чистый JSON.

    Запуск:
      powershell -ExecutionPolicy Bypass -File .\infra\save_key.ps1
#>
param(
    [string]$Out = ''
)

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Cache = Join-Path (Split-Path -Parent $Root) 'cache'
if (-not $Out) { $Out = Join-Path $Cache 'yc-key.json' }

Write-Host ''
Write-Host 'Сохраняем статический ключ доступа Yandex Object Storage' -ForegroundColor Cyan
Write-Host 'Значения вставляйте через Ctrl+V. В переписку они не попадут.' -ForegroundColor DarkGray
Write-Host ''

$keyId = Read-Host 'Key ID'
$secret = Read-Host 'Secret key'

$keyId = $keyId.Trim()
$secret = $secret.Trim()

$errors = @()
if ($keyId.Length -ne 25) { $errors += "Key ID: ожидается 25 символов, получено $($keyId.Length)" }
if ($secret.Length -ne 40) { $errors += "Secret: ожидается 40 символов, получено $($secret.Length)" }
if ($secret -eq $keyId) { $errors += 'Secret совпадает с Key ID - значения перепутаны' }
if ($secret -match '\s') { $errors += 'В Secret есть пробелы или переводы строк' }

if ($errors.Count -gt 0) {
    Write-Host ''
    Write-Host 'Проверка не прошла:' -ForegroundColor Red
    $errors | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    Write-Host ''
    Write-Host 'Скопируйте значения ещё раз. Если Secret не сходится по длине -' -ForegroundColor Yellow
    Write-Host 'удалите ключ в консоли и создайте новый.' -ForegroundColor Yellow
    exit 1
}

$payload = [ordered]@{ key_id = $keyId; secret = $secret }
$json = $payload | ConvertTo-Json -Compress
New-Item -ItemType Directory -Path (Split-Path -Parent $Out) -Force | Out-Null
[IO.File]::WriteAllText($Out, $json, [Text.UTF8Encoding]::new($false))

Write-Host ''
Write-Host "Сохранено: $Out" -ForegroundColor Green
Write-Host ("Key ID: " + $keyId) -ForegroundColor Gray
Write-Host ("Secret: " + $secret.Substring(0, 4) + '...' + $secret.Substring($secret.Length - 4)) -ForegroundColor Gray
