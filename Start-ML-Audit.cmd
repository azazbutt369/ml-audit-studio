@echo off
setlocal
cd /d "%~dp0"
echo ML Audit Studio - synthetic-only Secure MCP Tunnel
echo This launcher uses Python 3.12 and the official OpenAI tunnel client.
echo Keep this window open during setup and testing.
if not exist "apps\chatgpt\dist\widget.html" (
  where npm >nul 2>&1
  if errorlevel 1 goto fail
)
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>&1
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3.12 -m venv .venv
  )
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.lock
if errorlevel 1 goto fail
if defined CONTROL_PLANE_TUNNEL_ID (
  ".venv\Scripts\python.exe" secure_tunnel.py --tunnel-id "%CONTROL_PLANE_TUNNEL_ID%"
) else (
  ".venv\Scripts\python.exe" secure_tunnel.py
)
if errorlevel 1 goto fail
exit /b 0
:fail
echo Launcher stopped. Check Python 3.12, network access and the messages above.
pause
exit /b 1
