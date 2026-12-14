@echo off
chcp 65001 >nul
cd /d "%~dp0"
where ffmpeg >nul 2>nul || (echo Chua co ffmpeg. Mo PowerShell va chay: winget install Gyan.FFmpeg  roi mo lai file nay. & pause & exit /b)
if not exist .venv (
  echo Dang cai dat lan dau...
  py -3 -m venv .venv || python -m venv .venv
  call .venv\Scripts\activate.bat
  pip install -r requirements.txt
) else (
  call .venv\Scripts\activate.bat
)
if not exist config.toml copy config.example.toml config.toml >nul
if not exist .env copy .env.example .env >nul
start "" http://127.0.0.1:7860
python -m stickstory web
pause
