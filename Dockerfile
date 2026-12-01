FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-writer tesseract-ocr tesseract-ocr-eng fontconfig fonts-liberation && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY . /app
RUN useradd --create-home app && mkdir -p /private && chown app:app /private
USER app
ENV STORAGE_ROOT=/private/storage DATABASE_URL=sqlite:////private/app.db
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
