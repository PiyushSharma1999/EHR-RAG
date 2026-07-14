# EHR RAG System — Setup & Testing Guide

## Quick Start

This guide walks through setting up and testing the complete EHR RAG system.

## Step 1: Virtual Environment & Dependencies

```bash
cd /Users/pshar169/Documents/ehr-rag

# Create virtual environment (if not already done)
python3 -m venv venv

# Activate it
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Step 2: PostgreSQL Database

The system uses PostgreSQL with pgvector for vector storage.

### Option A: Local PostgreSQL

If you have PostgreSQL installed locally:

```bash
# Create the database
createdb ehr_rag

# Add pgvector extension
psql ehr_rag -c "CREATE EXTENSION IF NOT EXISTS vector;"

# Update .env
cat > .env << EOF
DATABASE_URL=postgresql://postgres:@localhost:5432/ehr_rag
ANTHROPIC_API_KEY=your_api_key_here
EOF
```

### Option B: Docker PostgreSQL

If you prefer Docker:

```bash
docker run -d \
  --name ehr-postgres \
  -e POSTGRES_DB=ehr_rag \
  -e POSTGRES_HOST_AUTH_METHOD=trust \
  -p 5432:5432 \
  pgvector/pgvector:pg16

# Create .env
cat > .env << EOF
DATABASE_URL=postgresql://postgres:@localhost:5432/ehr_rag
ANTHROPIC_API_KEY=your_api_key_here
EOF
```

### Option C: Cloud Database

For Managed PostgreSQL (AWS RDS, Azure Database, etc.):

```bash
# Update DATABASE_URL in .env with your cloud connection string
cat > .env << EOF
DATABASE_URL=postgresql://user:password@cloud-host.region.amazonaws.com:5432/ehr_rag
ANTHROPIC_API_KEY=your_api_key_here
EOF
```

**Note:** You may need to add pgvector extension to cloud databases manually.

## Step 3: Claude API Key

Get your API key from [console.anthropic.com](https://console.anthropic.com):

1. Go to API Keys section
2. Create a new API key
3. Add to .env: `ANTHROPIC_API_KEY=sk-ant-...`

## Step 4: Initialize Database

On first run, create tables and indexes:

```bash
source venv/bin/activate
python -m src.ingest ./fhir --init-db --sample 1
```

This will:
- Create the `chunks` table with vector column
- Create IVFFLAT index for similarity search
- Process 1 sample file to verify setup

Output should be:
```
Initializing database...
Found 1 FHIR files
Processing file 1/1: ./fhir/.../patient.json
Stored N chunks
✓ Successfully ingested 1 chunks
```

## Step 5: Ingest Data

Process a small sample first to verify everything works:

```bash
# Test with 10 files
python -m src.ingest ./fhir --sample 10 --batch-size 16

# Full ingestion (takes time)
python -m src.ingest ./fhir --batch-size 32
```

Monitor progress:
```bash
# In another terminal, watch database growth
while true; do
  python -c "
from src.vector_store import VectorStore
vs = VectorStore()
print(f'Total chunks: {vs.count_chunks()}')
vs.close()
  "
  sleep 5
done
```

## Step 6: Test Retrieval

Query the system to verify it's working:

```bash
# Simple query
python -m src.main query "What conditions did the patient have?"

# With more context
python -m src.main query "What medications did the patient receive?" --top-k 10

# Filter to specific resource types
python -m src.main query "recent lab results" --top-k 5
```

Expected output:
```
✓ Retrieved 5 relevant chunks

Answer:
[Claude's grounded answer based on retrieved chunks]

Sources:
[1] Condition (2024-01-15)
    Similarity: 0.892
    Text: Patient was diagnosed with...
...
```

## Step 7: Python API Usage

The system can also be used programmatically:

```python
from src.vector_store import VectorStore
from src.embeddings import EmbeddingModel
from src.retriever import Retriever
from src.generator import generate_answer

# Initialize components
vector_store = VectorStore()
embedder = EmbeddingModel()
retriever = Retriever(vector_store, embedder)

# Retrieve
chunks = retriever.retrieve(
    "What medications is the patient taking?",
    top_k=5
)

# Generate grounded answer
answer, sources = generate_answer(
    "What medications is the patient taking?",
    retrieved_chunks=chunks
)

print("Answer:", answer)
print("Sources:", sources)

vector_store.close()
```

## Testing Checklist

### 1. Module Imports
```bash
python -c "from src.config import DATABASE_URL; print('✓ Config OK')"
python -c "from src.fhir_parser import FHIRBundle; print('✓ Parser OK')"
python -c "from src.chunker import ChunkGenerator; print('✓ Chunker OK')"
python -c "from src.embeddings import EmbeddingModel; print('✓ Embeddings OK')"
python -c "from src.vector_store import VectorStore; print('✓ Vector Store OK')"
python -c "from src.retriever import Retriever; print('✓ Retriever OK')"
python -c "from src.generator import GroundedGenerator; print('✓ Generator OK')"
```

### 2. Database Connection
```bash
python -c "
from src.vector_store import VectorStore
vs = VectorStore()
count = vs.count_chunks()
print(f'✓ Database connected. Chunks: {count}')
vs.close()
"
```

### 3. Data Ingestion
```bash
# Ingest small sample
python -m src.ingest ./fhir --sample 5 --batch-size 8

# Verify chunks were stored
python -c "
from src.vector_store import VectorStore
vs = VectorStore()
print(f'✓ Ingestion complete. Total chunks: {vs.count_chunks()}')
vs.close()
"
```

### 4. Retrieval
```bash
# Test retrieval
python -c "
from src.vector_store import VectorStore
from src.embeddings import EmbeddingModel
from src.retriever import Retriever

retriever = Retriever(VectorStore(), EmbeddingModel())
chunks = retriever.retrieve('What conditions does the patient have?', top_k=3)
print(f'✓ Retrieval works. Found {len(chunks)} chunks')
for chunk in chunks:
    print(f'  - {chunk[\"resource_type\"]}: {chunk[\"text\"][:50]}...')
"
```

### 5. Generation (Requires API Key)
```bash
# Set API key first
export ANTHROPIC_API_KEY='sk-ant-...'

# Test generation
python -c "
from src.generator import GroundedGenerator

generator = GroundedGenerator()
chunks = [{
    'text': 'Patient has diabetes diagnosed 2024-01-15',
    'resource_type': 'Condition',
    'date': '2024-01-15',
    'similarity': 0.95
}]

answer, _ = generator.generate('What conditions does the patient have?', chunks)
print('✓ Generation works!')
print('Answer:', answer[:100] + '...')
"
```

## Troubleshooting

### Database Errors

**"Connection refused"**
```bash
# Check if PostgreSQL is running
pg_isready -h localhost -p 5432

# If using Docker, start it
docker start ehr-postgres
```

**"Extension vector not found"**
```bash
# Install pgvector in the database
psql ehr_rag -c "CREATE EXTENSION vector;"
```

**"permission denied"**
```bash
# Check DATABASE_URL is correct
cat .env | grep DATABASE_URL

# Verify database exists
psql postgres -l | grep ehr_rag
```

### Import Errors

**"No module named 'sentence_transformers'"**
```bash
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Or specific package
pip install sentence-transformers==3.0.0
```

**"No module named 'src'"**
```bash
# Make sure you're in the project root
cd /Users/pshar169/Documents/ehr-rag

# Run with python -m to ensure proper module path
python -m src.ingest ./fhir --sample 1
```

### Performance Issues

**Ingestion is slow**
- Reduce batch size: `--batch-size 16`
- Use GPU: `export EMBEDDING_DEVICE=cuda`
- Try smaller embedding model (update in config)

**Queries are slow**
- Indices may not exist. Reinitialize: `python -m src.ingest ./fhir --init-db --sample 1`
- Use GPU for embeddings

**Out of memory**
- Reduce batch size
- Process fewer files with `--sample`
- Use smaller embedding model

## Next Steps

1. **Ingestion** — Load all FHIR data (may take 30 min - 2 hours)
2. **Evaluation** — Build test QA pairs to measure retrieval quality
3. **Frontend** — Build web UI for interactive queries
4. **Observability** — Add Grafana dashboards for monitoring

## Files Structure

```
.env                      # Configuration (created during setup)
.env.example              # Example configuration
requirements.txt          # Python dependencies
README.md                 # Main documentation
SETUP.md                  # This file

src/
├── __init__.py           # Package init
├── config.py             # Configuration and environment
├── fhir_parser.py        # Parse Synthea FHIR bundles
├── chunker.py            # Convert FHIR → natural language
├── embeddings.py         # Embedding generation
├── vector_store.py       # pgvector storage
├── retriever.py          # Semantic search
├── generator.py          # Claude-based answer generation
├── ingest.py             # CLI for ingestion
└── main.py               # Main CLI for queries

fhir/                      # Synthea FHIR bundles
  └── [patient_id]/       # Organized by patient hash
      └── *.json          # Patient bundle files
```
