<#
    Настройка облачных модулей Yandex Cloud для проекта «Автоматизация МО».

    Что делает (идемпотентно):
      1. проверяет yc и авторизацию;
      2. настраивает профиль (cloud-id, folder-id);
      3. создаёт сервисный аккаунт automation-mo и выдаёт роли;
      4. выпускает статический ключ доступа и кладёт его в ..\cache\yc-key.json;
      5. создаёт бакет Object Storage и включает версионирование;
      6. пробует создать сообщество и проект DataSphere через CLI;
      7. печатает ручные шаги, которые нельзя сделать через API.

    Запуск:
      powershell -ExecutionPolicy Bypass -File .\infra\setup_yandex.ps1 `
          -CloudId "<cloud-id>" -FolderId "<folder-id>" -Bucket "automation-mo-martynov"
#>
param(
    [Parameter(Mandatory = $true)][string]$CloudId,
    [Parameter(Mandatory = $true)][string]$FolderId,
    [string]$Bucket = 'automation-mo-martynov',
    [string]$ServiceAccount = 'automation-mo',
    [string]$CommunityName = 'automation-mo',
    [string]$ProjectName = 'cats-anomaly'
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Cache = Join-Path (Split-Path -Parent $Root) 'cache'
$KeyPath = Join-Path $Cache 'yc-key.json'
New-Item -ItemType Directory -Path $Cache -Force | Out-Null

function Step($text) { Write-Host ("[шаг] " + $text) -ForegroundColor Cyan }
function Ok($text)   { Write-Host ("      " + $text) -ForegroundColor Green }
function Warn($text) { Write-Host ("      " + $text) -ForegroundColor Yellow }

# ---------- 1. проверка CLI ----------
Step 'проверка yc CLI'
$yc = Get-Command yc -ErrorAction SilentlyContinue
if (-not $yc) {
    throw 'yc CLI не установлен. Нужна установка (см. infra\README.md).'
}
Ok ((yc --version) -join ' ')

Step 'проверка авторизации'
$whoami = yc iam user-account list --format json 2>$null
if (-not $whoami) {
    throw 'yc не авторизован. Выполните `yc init` или передайте OAuth-токен.'
}
Ok 'авторизация есть'

# ---------- 2. профиль ----------
Step "профиль: cloud $CloudId, folder $FolderId"
yc config set cloud-id $CloudId | Out-Null
yc config set folder-id $FolderId | Out-Null
Ok 'профиль настроен'

# ---------- 3. сервисный аккаунт ----------
Step "сервисный аккаунт $ServiceAccount"
$existing = yc iam service-account list --format json | ConvertFrom-Json |
            Where-Object { $_.name -eq $ServiceAccount }
if ($existing) {
    $saId = $existing.id
    Ok "уже существует: $saId"
} else {
    $created = yc iam service-account create --name $ServiceAccount --format json | ConvertFrom-Json
    $saId = $created.id
    Ok "создан: $saId"
}

# ---------- 4. роли ----------
Step 'выдача ролей на каталог'
foreach ($role in @('storage.admin', 'datasphere.user', 'editor')) {
    $args = @('resource-manager', 'folder', 'add-access-binding',
              '--id', $FolderId, '--role', $role,
              '--service-account-id', $saId)
    try {
        & yc @args 2>$null | Out-Null
        Ok "роль $role выдана"
    } catch {
        Warn "не удалось выдать $role (возможно, уже есть или нет прав)"
    }
}

# ---------- 5. статический ключ ----------
Step 'статический ключ доступа'
if (Test-Path $KeyPath) {
    Ok "ключ уже сохранён: $KeyPath"
} else {
    $key = yc iam access-key create --service-account-name $ServiceAccount --format json | ConvertFrom-Json
    $payload = [ordered]@{
        key_id      = $key.access_key.id
        secret      = $key.secret
        bucket      = $Bucket
        endpoint    = 'https://storage.yandexcloud.net'
        cloud_id    = $CloudId
        folder_id   = $FolderId
        created_at  = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
    }
    $payload | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $KeyPath -Encoding UTF8
    Ok "ключ сохранён в cache (в git не попадёт)"
}

# ---------- 6. бакет ----------
Step "бакет $Bucket"
$buckets = yc storage bucket list --format json | ConvertFrom-Json
if ($buckets | Where-Object { $_.name -eq $Bucket }) {
    Ok 'бакет уже существует'
} else {
    yc storage bucket create --name $Bucket --default-storage-class standard --max-size 5368709120 | Out-Null
    Ok 'бакет создан'
}

Step 'версионирование и жизненный цикл'
try {
    yc storage bucket update --name $Bucket --versioning enabled | Out-Null
    Ok 'версионирование включено'
} catch {
    Warn 'не удалось включить версионирование'
}

# ---------- 7. DataSphere ----------
Step 'сообщество и проект DataSphere'
$communityCmd = (yc datasphere --help 2>$null) -join ' '
if ($communityCmd -match 'community') {
    $communities = yc datasphere community list --format json 2>$null | ConvertFrom-Json
    $community = $communities | Where-Object { $_.name -eq $CommunityName }
    if ($community) {
        $communityId = $community.id
        Ok "сообщество есть: $communityId"
    } else {
        $communityId = (yc datasphere community create --name $CommunityName --description 'Проект Автоматизация МО' --format json | ConvertFrom-Json).id
        Ok "сообщество создано: $communityId"
    }

    $projects = yc datasphere project list --community-id $communityId --format json 2>$null | ConvertFrom-Json
    if ($projects | Where-Object { $_.name -eq $ProjectName }) {
        Ok "проект уже есть"
    } else {
        yc datasphere project create --name $ProjectName --community-id $communityId `
            --description 'Обнаружение аномалий CATS' | Out-Null
        Ok 'проект создан'
    }
} else {
    Warn 'в этой версии CLI команд DataSphere нет - создать сообщество и проект нужно в консоли'
    Warn 'консоль: console.yandex.cloud → DataSphere → Сообщества → Создать'
}

# ---------- 8. что осталось руками ----------
Write-Host ''
Write-Host '=== Осталось сделать вручную ===' -ForegroundColor Yellow
Write-Host '1. DataSphere → ваш проект → Ресурсы → Коннектор S3:'
Write-Host '     endpoint https://storage.yandexcloud.net, бакет ' $Bucket
Write-Host '     key_id и secret - в cache\yc-key.json'
Write-Host '2. Проект → Участники → скопировать ссылку-приглашение и отправить преподавателю'
Write-Host '3. Проверить, что платёжный аккаунт активен (billing)'
Write-Host ''
Write-Host ("Ключ доступа: " + $KeyPath) -ForegroundColor Green
