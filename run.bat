@echo off
cd /d "%~dp0"

if not exist ".env" (
  if exist ".env.example" (
    copy /Y ".env.example" ".env" >nul
  )
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$procs = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and (($_.CommandLine -match '(^|\\s)-m\\s+bot\\.main(\\s|$)') -or ($_.CommandLine -match 'bot\\\\main\\.py')) }; if($procs){ Write-Host 'Bot is already running in another console.'; exit 1 }"
if errorlevel 1 (
  echo.
  echo Bot is already running. Close the existing console first.
  pause
  exit /b 1
)

python -m bot.main
if errorlevel 1 pause
