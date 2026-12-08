@echo off
chcp 65001 >nul
title Threads Studio - Lich tu dang (Node.js)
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
echo Lich tu dang dang chay, kiem tra moi 12 phut. Giu cua so nay mo.
node lib/scheduler.js --loop %*
pause
