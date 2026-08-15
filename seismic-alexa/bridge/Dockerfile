FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8099

# El puente vive en la red local: un sismo no es momento para depender de que
# internet siga en pie.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8099"]
