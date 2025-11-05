@echo off
cd ..
call venv\Scripts\activate.bat
uvicorn app.main:app --reload