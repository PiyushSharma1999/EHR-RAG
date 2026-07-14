# Docker Setup Guide

This guide shows how to run the EHR RAG system using Docker.

## Quick Start (PostgreSQL Only)

If you want to run the Python app locally but use Docker for the database:

```bash
# Start PostgreSQL + pgvector
docker-compose up -d

# Wait for database to be ready
docker-compose ps

# Set up environment
cp .env.example .env
# Edit .env with ANTHROPIC_API_KEY

# Run ingestion (from your local machine)
python -m src.ingest ./fhir --init-db --sample 10

# Run queries
python -m src.main query "What conditions did the patient have?"

# Stop when done
docker-compose down
```

**Connection string:** `postgresql://postgres:@localhost:5432/ehr_rag`

## Full Stack (PostgreSQL + Python App in Docker)

If you want everything containerized:

```bash
# Build and start both services
docker-compose -f docker-compose.full.yml up -d

# Wait for services to be ready (check logs)
docker-compose -f docker-compose.full.yml logs -f

# Get a shell in the app container
docker-compose -f docker-compose.full.yml exec app bash

# Inside container, initialize database
python -m src.ingest ./fhir --init-db --sample 10

# Run queries inside container
python -m src.main query "What conditions did the patient have?"

# View logs
docker-compose -f docker-compose.full.yml logs app

# Stop all services
docker-compose -f docker-compose.full.yml down
```

## File Descriptions

### docker-compose.yml
- **PostgreSQL only** (simplest setup)
- Useful if you prefer running the Python app locally with a cloud IDE
- Database accessible at `localhost:5432`

### docker-compose.full.yml
- **PostgreSQL + Python app** (fully containerized)
- Good for isolated development or deployment
- App and database communicate via internal Docker network
- FHIR data mounted as read-only volume
- Output data mounted as shared volume

### Dockerfile
- Builds the Python application image
- Based on Python 3.11 slim
- Installs all dependencies from requirements.txt
- Mounts FHIR data and output directories

### scripts/init-db.sql
- Initialization script run when PostgreSQL starts
- Creates pgvector extension
- Runs only on first container startup

## Usage Patterns

### Pattern 1: Local Development (PostgreSQL in Docker)

```bash
# Terminal 1: Start database
docker-compose up -d postgres

# Terminal 2: Run ingestion + queries locally
export DATABASE_URL="postgresql://postgres:@localhost:5432/ehr_rag"
export ANTHROPIC_API_KEY="sk-ant-..."
python -m src.ingest ./fhir --sample 100
python -m src.main query "test"

# Stop database
docker-compose down
```

### Pattern 2: Full Container Development

```bash
# Start all services
docker-compose -f docker-compose.full.yml up -d

# Work inside container
docker-compose -f docker-compose.full.yml exec app bash
cd /app
python -m src.ingest ./fhir --init-db --sample 100
python -m src.main query "test"
exit

# View logs
docker-compose -f docker-compose.full.yml logs -f app

# Stop services
docker-compose -f docker-compose.full.yml down
```

### Pattern 3: One-off Commands

```bash
# Initialize database only
docker-compose -f docker-compose.full.yml run app \
  python -m src.ingest ./fhir --init-db --sample 1

# Ingest all data
docker-compose -f docker-compose.full.yml run app \
  python -m src.ingest ./fhir

# Query without keeping containers running
docker-compose -f docker-compose.full.yml run --rm app \
  python -m src.main query "What conditions?"
```

## Configuration

### Environment Variables (in .env or docker-compose)

```env
# Database
DATABASE_URL=postgresql://postgres:@postgres:5432/ehr_rag

# Claude API
ANTHROPIC_API_KEY=sk-ant-...

# Embeddings
EMBEDDING_DEVICE=cpu          # or cuda for GPU
EMBEDDING_MODEL=all-MiniLM-L6-v2
```

### Docker Environment Overrides

```bash
# Set at runtime
docker-compose -f docker-compose.full.yml run app \
  -e EMBEDDING_DEVICE=cuda \
  python -m src.ingest ./fhir --sample 10
```

## Volumes

### PostgreSQL Data
- **docker-compose.yml:** `postgres_data:/var/lib/postgresql/data`
- Persists database between container restarts
- Removed with `docker-compose down -v`

### Application Data (full stack only)
- **fhir:** `./fhir:/app/fhir:ro` (read-only)
- **data:** `./data:/app/data` (output artifacts)

## Networking

Both compose files create a `ehr-rag-network` bridge network:
- PostgreSQL is accessible at `postgres:5432` from app container
- From local machine, use `localhost:5432`

## Common Commands

```bash
# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Get a shell in database
docker-compose exec postgres psql -U postgres -d ehr_rag

# Get a shell in app
docker-compose -f docker-compose.full.yml exec app bash

# Stop services (keep volumes)
docker-compose down

# Stop and remove volumes
docker-compose down -v

# Rebuild images
docker-compose -f docker-compose.full.yml build --no-cache

# View container status
docker-compose ps

# View resource usage
docker stats
```

## Database Management

### Connect to PostgreSQL Inside Docker

```bash
# Using docker-compose
docker-compose exec postgres psql -U postgres -d ehr_rag

# Or find the container ID
docker ps  # find postgres container
docker exec -it <container_id> psql -U postgres -d ehr_rag

# Inside psql
ehr_rag=# SELECT COUNT(*) FROM chunks;
ehr_rag=# SELECT extname FROM pg_extension;
ehr_rag=# \dt  # list tables
ehr_rag=# \q   # quit
```

### Backup Database

```bash
# Backup PostgreSQL database
docker-compose exec postgres pg_dump -U postgres ehr_rag > backup.sql

# Restore from backup
docker-compose exec -T postgres psql -U postgres ehr_rag < backup.sql
```

## Troubleshooting

### "Connection refused"
```bash
# Check if services are running
docker-compose ps

# View logs to see errors
docker-compose logs postgres

# Restart services
docker-compose restart
```

### "Database does not exist"
```bash
# The database should be created automatically
# If not, check init script ran:
docker-compose logs postgres | grep "CREATE EXTENSION"

# Or create manually
docker-compose exec postgres createdb -U postgres ehr_rag
```

### "Permission denied writing to volume"
```bash
# Ensure ./fhir and ./data directories exist
mkdir -p fhir data

# On Linux, may need to fix permissions
sudo chown -R 1000:1000 ./data
```

### "Out of memory"
```bash
# Increase Docker memory limit
# Docker Desktop: Preferences → Resources → Memory
# Docker CLI: docker run --memory=4g ...
```

### "Embedding too slow"
```bash
# For GPU support, use nvidia-docker
# docker-compose exec app nvidia-smi  # verify GPU access
# Set EMBEDDING_DEVICE=cuda in .env
```

## Production Deployment

For production, consider:

1. **Use named volume for PostgreSQL:**
   ```yaml
   volumes:
     postgres_data:
       driver: local
       driver_opts:
         type: tmpfs
         device: tmpfs
   ```

2. **Add resource limits:**
   ```yaml
   services:
     postgres:
       deploy:
         resources:
           limits:
             cpus: '2'
             memory: 4G
   ```

3. **Use environment file:**
   ```bash
   docker-compose --env-file .env.production up -d
   ```

4. **Enable logging:**
   ```yaml
   logging:
     driver: "json-file"
     options:
       max-size: "10m"
       max-file: "3"
   ```

5. **Use secrets for sensitive data:**
   ```yaml
   secrets:
     anthropic_api_key:
       file: ./secrets/anthropic.txt
   
   services:
     app:
       secrets:
         - anthropic_api_key
       environment:
         ANTHROPIC_API_KEY_FILE: /run/secrets/anthropic_api_key
   ```

## GPU Support

For GPU-accelerated embeddings:

### Prerequisites
- NVIDIA GPU with CUDA support
- nvidia-docker installed
- Docker 19.03+

### Setup
```bash
# Use nvidia docker runtime
docker-compose -f docker-compose.full.yml run app \
  --gpus all \
  python -m src.ingest ./fhir --sample 100
```

### Or modify docker-compose:
```yaml
app:
  runtime: nvidia
  environment:
    NVIDIA_VISIBLE_DEVICES: all
    EMBEDDING_DEVICE: cuda
```

## References

- [pgvector Docker Image](https://hub.docker.com/r/pgvector/pgvector)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [PostgreSQL in Docker](https://hub.docker.com/_/postgres)
