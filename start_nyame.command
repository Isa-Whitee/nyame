#!/bin/bash
# Mac: double-click to install what Nyame needs and open it in your browser.
cd "$(dirname "$0")"
echo "Installing Nyame's packages (first time only takes a minute)..."
python3 -m pip install --user --quiet -r requirements.txt || { echo "Python 3 is needed: https://www.python.org/downloads/"; read -p "Press Return to close"; exit 1; }
echo "Starting Nyame. It opens in your browser. Close this window to stop it."
python3 -m streamlit run src/app.py
