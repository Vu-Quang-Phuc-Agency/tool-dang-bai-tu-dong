@echo off
chcp 65001 >nul
title Threads Studio (Node.js)
cd /d "%~dp0node"
where node >nul 2>nul
if errorlevel 1 (
  echo Khong tim thay Node.js. Cai Node.js 20 tro len tai https://nodejs.org
  pause
  exit /b 1
)
if not exist node_modules (
  echo Lan dau chay: dang cai thu vien Node.js...
  call npm install
  if errorlevel 1 (
    echo Cai thu vien that bai. Kiem tra mang roi chay lai.
    pause
    exit /b 1
  )
)
echo Dang mo Threads Studio... Giu cua so nay mo trong luc dung tool.
node cli.js %*
pause
