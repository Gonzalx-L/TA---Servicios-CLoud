FROM node:24-alpine AS interfaz
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY prompts ./prompts
COPY data/demo ./data/demo
COPY --from=interfaz /frontend/dist ./frontend/dist
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
