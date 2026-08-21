FROM python:3.12-slim

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend ./backend
COPY frontend ./frontend

# Persist the SQLite DB outside the image layer if you mount a volume here
ENV NODDLE_DB_PATH=/app/backend/noddle.db
ENV NODDLE_SECRET_KEY=change-this-in-production

EXPOSE 8000
WORKDIR /app/backend
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
