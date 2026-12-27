@echo off
chcp 65001 >nul
setlocal
title UNDERTALE 引擎级原速高帧率一键安装器

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.8 或更高版本：https://www.python.org/downloads/
    echo 安装时记得勾选 "Add Python to PATH"。
    echo.
    pause
    exit /b 1
)

python -X utf8 "%~dp0scripts\builder.py" %*
echo.
pause
