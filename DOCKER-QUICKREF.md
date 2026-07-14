# Docker Quick Reference

## Three Setup Options

### Option 1: PostgreSQL Only (Recommended for Development)
Best for: Local development with your IDE

```bash
# Start PostgreSQL in Docker
docker-compose up -d

# Connection string for local machine
export DATABASE_URL="postgresql://postgres:@localhost:5432/ehr_rag"

# Run Python app locally
python -m src.ingest ./fhir --init-db --sample 10
python -m src.main query "test"

# Stop database
docker-compose down
```

**File:** `docker-compose.yml`

---

### Option 2: Full Stack (PostgreSQL + App)
Best for: Fully containerized, reproducible environment

```bash
# Start both services
docker-compose -f docker-compose.full.yml up -d

# Wait for services
docker-compose -f docker-compose.full.yml logs postgres

# Run commands inside container
docker-compose -f docker-compose.full.yml exec app bash
python -m src.ingest ./fhir --init-db --sample 10
python -m src.main query "test"
exit

# Stop everything
docker-compose -f docker-compose.full.yml down
```

**File:** `docker-compose.full.yml`

---

### Option 3: Development with pgAdmin
Best for: Database visualization and debugging

```bash
# Start PostgreSQL + pgAdmin
docker-compose -f docker-compose.dev.yml up -d

# Access pgAdmin at http://localhost:5050
# Login: admin@example.com / admin
# Add server: Host=postgres, Port=5432, User=postgres, Password=postgres

# Connection string
export DATABASE_URL="postgresql://postgres:postgres@localhost:5432/ehr_rag"

# Run Python app locally
python -m src.ingest ./fhir --init-db --sample 10

# Stop services
docker-compose -f docker-compose.dev.yml down
```

**File:** `docker-compose.dev.yml`

---

## Common Commands

### Start Services
```bash
docker-compose up -d              # Option 1
docker-compose -f docker-compose.full.yml up -d    # Option 2
docker-compose -f docker-compose.dev.yml up -d     # Option 3
```

### View Logs
```bash
docker-compose logs -f postgres     # PostgreSQL logs
docker-compose -f docker-compose.full.yml logs -f app  # App logs
docker-compose logs --tail 50       # Last 50 lines
```

### Get Shell Access
```bash
# Database shell
docker-compose exec postgres psql -U postgres -d ehr_rag

# App shell (full stack)
docker-compose -f docker-compose.full.yml exec app bash
```

### Stop Services
```bash
docker-compose down                 # Stop, keep volumes
docker-compose down -v              # Stop, delete volumes (clean slate)
```

### View Container Status
```bash
docker-compose ps
docker stats                        # Resource usage
```

### Rebuild Images
```bash
docker-compose -f docker-compose.full.yml build --no-cache
```

---

## Database Operations

### Check if Database is Ready
```bash
docker-compose exec postgres pg_isready -U postgres -d ehr_rag
```

### View Chunk Count
```bash
docker-compose exec postgres psql -U postgres -d ehr_rag -c "SELECT COUNT(*) FROM chunks;"
```

### Backup Database
```bash
docker-compose exec postgres pg_dump -U postgres ehr_rag > backup.sql
```

### Restore Database
```bash
docker-compose exec -T postgres psql -U postgres ehr_rag < backup.sql
```

### Connect with psql
```bash
docker-compose exec postgres psql -U postgres -d ehr_rag

# Inside psql:
ehr_rag=# SELECT count(*) FROM chunks;
ehr_rag=# \dt  # list tables
ehr_rag=# \l   # list databases
ehr_rag=# \q   # quit
```

---

## Ingest & Query Examples

### Option 1 (Local Python + Docker DB)
```bash
# Terminal 1: Start database
docker-compose up -d
export DATABASE_URL="postgresql://postgres:@localhost:5432/ehr_rag"

# Terminal 2: Run ingestion
python -m src.ingest ./fhir --init-db --sample 10

# Run query
python -m src.main query "What conditions did the patient have?"

# Stop database
docker-compose down
```

### Option 2 (Everything in Docker)
```bash
# Start everything
docker-compose -f docker-compose.full.yml up -d

# Run ingestion inside container
docker-compose -f docker-compose.full.yml run app \
  python -m src.ingest ./fhir --init-db --sample 10

# Run query
docker-compose -f docker-compose.full.yml run app \
  python -m src.main query "What conditions?"

# Or get interactive shell
docker-compose -f docker-compose.full.yml exec app bash
python -m src.ingest ./fhir --init-db --sample 100
python -m src.main query "test"

# Stop everything
docker-compose -f docker-compose.full.yml down
```

---

## Troubleshooting

### "Connection refused"
```bash
# Check if containers are running
docker-compose ps

# View logs
docker-compose logs postgres

# Restart
docker-compose restart postgres
```

### "Database doesn't exist"
```bash
# Create database manually
docker-compose exec postgres createdb -U postgres ehr_rag

# Or reinitialize
docker-compose down -v
docker-compose up -d
```

### "Permission denied"
```bash
# Ensure directories exist
mkdir -p fhir data

# Fix permissions (on Linux)
sudo chown -R $(id -u):$(id -g) ./data
```

### "Slow ingestion"
```bash
# Use smaller batch size
python -m src.ingest ./fhir --batch-size 8 --sample 100

# Or use GPU (if available)
export EMBEDDING_DEVICE=cuda
python -m src.ingest ./fhir --batch-size 32
```

---

## File Reference

| File | Purpose |
|------|---------|
| `docker-compose.yml` | PostgreSQL only (simplest) |
| `docker-compose.full.yml` | PostgreSQL + Python app |
| `docker-compose.dev.yml` | PostgreSQL + pgAdmin (for debugging) |
| `Dockerfile` | Python application image |
| `scripts/init-db.sql` | Database initialization |
| `.dockerignore` | Build context excludes |
| `DOCKER.md` | Full Docker documentation |

---

## Setup Checklist

- [ ] Install Docker & Docker Compose
- [ ] Clone repository
- [ ] Choose setup option (1, 2, or 3 above)
- [ ] Start services with docker-compose
- [ ] Create `.env` file with `ANTHROPIC_API_KEY`
- [ ] Test database connection
- [ ] Initialize database (`--init-db`)
- [ ] Ingest sample data (`--sample 10`)
- [ ] Run test query
- [ ] Read full docs in `DOCKER.md`

---

## Quick Walkthrough

```bash
# 1. Choose your option (1 = easiest)
docker-compose up -d

# 2. Set up environment
cp .env.example .env
# Edit .env: add your ANTHROPIC_API_KEY

# 3. Initialize database (one time)
export DATABASE_URL="postgresql://postgres:@localhost:5432/ehr_rag"
python -m src.ingest ./fhir --init-db --sample 1

# 4. Ingest sample data
python -m src.ingest ./fhir --sample 100

# 5. Test a query
python -m src.main query "What conditions did the patient have?"

# 6. When done
docker-compose down
```

See `DOCKER.md` for complete documentation.
