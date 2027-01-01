FROM python:3.11-slim

WORKDIR /app

# Les dépendances d'abord : Docker garde cette étape en mémoire
# tant que requirements.txt ne change pas.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .
COPY templates/ templates/
COPY static/ static/

# Le service ne tourne pas en administrateur (root).
USER 10001

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
