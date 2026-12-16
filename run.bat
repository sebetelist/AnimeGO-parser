@echo off
chcp 65001 >nul
cd /d "%~dp0"
title AnimeGO parser

rem Ищем установленный Python: сначала лаунчер py, потом python из PATH
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY (
    python --version >nul 2>&1 && set "PY=python"
)

if not defined PY (
    echo.
    echo Python не найден.
    echo Скачайте его с https://www.python.org/downloads/ и при установке
    echo поставьте галочку "Add python.exe to PATH". Потом запустите этот файл снова.
    echo.
    pause
    exit /b 1
)

%PY% anime_parser.py

echo.
pause
