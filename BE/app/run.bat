@echo off
cd ..
call venv\Scripts\activate.bat
cd app
uvicorn main:app --reload