FROM python:3.11-slim

WORKDIR /app

# Install dependencies from backend requirements
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all source files (including backend folder)
COPY . .

# Expose FastAPI port
EXPOSE 8000

# Start server using backend.main package path
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
