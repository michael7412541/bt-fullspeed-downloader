@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ========================================
echo   BT 全速下載器 (aria2 + Web UI)
echo ========================================
echo.

:: Check Python 3
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [提示] 找不到 Python，正在嘗試透過 winget 自動安裝 Python 3...
    where winget >nul 2>nul
    if %errorlevel% equ 0 (
        winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
        echo.
        echo [完成] Python 安裝完成，請關閉此視窗後重新雙擊 start.bat！
        pause
        exit /b 0
    ) else (
        echo [錯誤] 找不到 Python 3，請先至 https://www.python.org/downloads/ 安裝（記得勾選 Add Python to PATH）。
        pause
        exit /b 1
    )
)

:: Check aria2c (local bin or system PATH)
if exist "%~dp0bin\aria2c.exe" goto :START_APP
where aria2c >nul 2>nul
if %errorlevel% equ 0 goto :START_APP

echo [提示] 找不到 aria2c，正在自動下載官方 aria2 攜帶版至 bin\aria2c.exe ...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$url = 'https://github.com/aria2/aria2/releases/download/release-1.37.0/aria2-1.37.0-win-64bit-build1.zip';" ^
  "$zip = Join-Path $env:TEMP 'aria2-win64.zip';" ^
  "$extract = Join-Path $env:TEMP 'aria2-win64-extract';" ^
  "Invoke-WebRequest -Uri $url -OutFile $zip;" ^
  "if (Test-Path $extract) { Remove-Item $extract -Recurse -Force };" ^
  "Expand-Archive -Path $zip -DestinationPath $extract -Force;" ^
  "$exe = Get-ChildItem -Path $extract -Filter 'aria2c.exe' -Recurse | Select-Object -First 1;" ^
  "New-Item -ItemType Directory -Force -Path 'bin' | Out-Null;" ^
  "Copy-Item -Path $exe.FullName -Destination 'bin\aria2c.exe' -Force;" ^
  "Remove-Item $zip -Force; Remove-Item $extract -Recurse -Force;"

if not exist "%~dp0bin\aria2c.exe" (
    echo [錯誤] 自動下載 aria2c.exe 失敗，請手動執行: winget install aria2.aria2
    pause
    exit /b 1
)
echo [完成] aria2c.exe 已自動安裝至 bin\aria2c.exe！
echo.

:START_APP
echo 正在啟動 BT 全速下載器並開啟瀏覽器...
python server.py --open %*
pause
