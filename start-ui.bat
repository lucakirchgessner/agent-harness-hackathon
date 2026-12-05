@echo off
rem Windows: double-click to start the Agent Harness UI (viewing runs). Starting new runs needs OpenCode and is tested on macOS only.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Setting up the Python environment ^(first start only^) ...
  py -3 -m venv .venv || python -m venv .venv || (echo Python 3.10+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
)
.venv\Scripts\python.exe -c "import duckdb, yaml, streamlit" >nul 2>&1 || .venv\Scripts\python.exe -m pip install -q -r requirements.txt -r frontend\requirements.txt
start "" http://localhost:8501
.venv\Scripts\python.exe -m streamlit run frontend\app.py --server.headless true --server.port 8501 --browser.gatherUsageStats false
pause
