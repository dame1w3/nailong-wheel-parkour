# 一键打包独立 Windows 桌面可执行文件：dist/NailongWheelParkour.exe
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    Write-Host "未检测到 .venv，正在创建虚拟环境并安装依赖..."
    python -m venv .venv
    & $Py -m pip install --upgrade pip
    & $Py -m pip install -r requirements.txt
}

Write-Host "开始使用 PyInstaller 打包单文件无控制台桌面版..."
& $Py -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name NailongWheelParkour `
    --hidden-import pygame `
    main.py

$ExePath = Join-Path $Root "dist\NailongWheelParkour.exe"
if (-not (Test-Path $ExePath)) {
    throw "打包失败：未生成 $ExePath"
}

$SizeMB = [Math]::Round((Get-Item $ExePath).Length / 1MB, 2)
Write-Host "打包成功：$ExePath ($SizeMB MB)"
