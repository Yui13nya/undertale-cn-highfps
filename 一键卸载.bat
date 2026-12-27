@echo off
chcp 65001 >nul
setlocal
title UNDERTALE 高帧率补丁一键卸载器

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 Python。
    pause
    exit /b 1
)

python -X utf8 "%~dp0scripts\builder.py" --uninstall %*
echo.
pause
