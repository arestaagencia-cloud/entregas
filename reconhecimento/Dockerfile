FROM mirror.gcr.io/library/python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy onnxruntime opencv-python-headless
WORKDIR /app
ENV MODELOS=/app/modelos
COPY baixar_modelos.sh rosto.py servidor.py ./
RUN sh baixar_modelos.sh
CMD ["python", "servidor.py"]
