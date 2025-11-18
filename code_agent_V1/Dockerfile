FROM python:3.12.10-slim

WORKDIR /app/

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

ENV PYTHONPATH=/app/server

COPY ./server /app/server

CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8000"]









