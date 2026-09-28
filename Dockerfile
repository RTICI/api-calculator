# Используем официальный легкий образ Python
FROM python:3.9-slim

# Устанавливаем рабочую директорию внутри контейнера
WORKDIR /app

# Копируем файл с зависимостями
COPY requirements.txt .

# Устанавливаем зависимости
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код приложения
COPY main.py .

# Указываем порт, который будет слушать приложение
EXPOSE 8000

# Команда для запуска API сервера
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]