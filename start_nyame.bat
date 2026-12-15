@echo off
rem Windows: double-click to install what Nyame needs and open it in your browser.
cd /d "%~dp0"
echo Installing Nyame's packages (first time only takes a minute)...
py -m pip install --quiet -r requirements.txt || (echo Python 3 is needed: https://www.python.org/downloads/ & pause & exit /b 1)
echo Starting Nyame. It opens in your browser. Close this window to stop it.
py -m streamlit run src\app.py
