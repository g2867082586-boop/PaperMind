@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
py -3.11 --version >nul 2>&1
if errorlevel 1 goto fallback
py -3.11 "%~dp0run_f2.py" --open %*
goto done
:fallback
python "%~dp0run_f2.py" --open %*
:done
set "rc=%errorlevel%"
if not "%rc%"=="0" (
    echo Please install Python 3.11 and check the error message above.
    pause
)
exit /b %rc%
