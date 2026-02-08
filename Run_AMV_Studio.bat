@echo off
title AMV Studio
echo ========================================
echo        AMV STUDIO - Flow Engine
echo ========================================
echo.
echo Starting Streamlit app...
echo Open http://localhost:8501 in your browser
echo.
cd /d "%~dp0"
python -m streamlit run amv_studio/app.py
pause
