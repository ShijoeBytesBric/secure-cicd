FROM python:3.12-slim

WORKDIR /app
COPY services/api/pyproject.toml ./pyproject.toml
RUN pip install --no-cache-dir "flask==3.1.1"
COPY services/api/app.py ./app.py

EXPOSE 8000
CMD ["python", "app.py"]
