@echo off
chcp 65001 >nul
title Threads Studio
cd /d "%~dp0tool"
echo Dang mo Threads Studio... Giu cua so nay mo trong luc dung tool, dong lai la tat tool.
python app.py
pause
