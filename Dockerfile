FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for building packages
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ src/
COPY .env .env 2>/dev/null || true

# Create volume mount point for FHIR data
RUN mkdir -p /app/fhir

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV EMBEDDING_DEVICE=cpu

# Default command: show help
CMD ["python", "-m", "src.main", "--help"]
