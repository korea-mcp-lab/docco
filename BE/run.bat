@echo off
call venv\Scripts\activate.bat
ENV=local uvicorn app.main:app --reload

