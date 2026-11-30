@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Cai thu vien MetaTrader5 cho Python ===
python -m pip install --upgrade MetaTrader5
echo.
echo === Cai Cloudflare Tunnel (cloudflared) ===
where cloudflared >nul 2>nul && (echo Da co cloudflared.) || winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements
echo.
echo Xong. Dong cua so nay, mo lai roi chay 2_chay_cau_noi.bat
pause
