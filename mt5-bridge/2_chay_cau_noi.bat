@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
title Cau noi MT5 - Tram Vang
:loop
python bridge.py
echo Cau noi da dung, tu chay lai sau 10 giay...
timeout /t 10 >nul
goto loop
