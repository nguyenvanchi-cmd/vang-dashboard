@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
title Cau noi MT5 - GIA LAP
python bridge.py --mock
pause
