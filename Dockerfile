FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends blender ffmpeg libegl1 libegl-mesa0 libgl1 libgl1-mesa-dri \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Utilisateur sans droits spéciaux ; le dossier jobs lui appartient
RUN useradd --create-home app && mkdir -p jobs && chown app:app jobs
USER app

ENV BLENDER=/usr/bin/blender
EXPOSE 8000
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
