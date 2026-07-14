# Quick Start Guide

The EHR RAG system has been fully built and is ready to test.

## What's Been Built (Steps 1-4 of 7)

✅ **Data Ingestion & Chunking** — Parse Synthea FHIR bundles, convert to natural-language chunks  
✅ **Vectorization** — Embed with sentence-transformers, store in pgvector  
✅ **Retrieval** — Semantic search with metadata filtering  
✅ **Generation** — Claude API with strict grounding and hallucination control  

🔲 **Evaluation** — Test QA pairs and metrics  
🔲 **Frontend** — Web UI  
🔲 **Observability** — Grafana dashboards  

## 30-Second Setup

```bash
# 1. Install dependencies (one time)
pip install -r requirements.txt

# 2. Set up PostgreSQL + API key (one time)
# See SETUP.md for detailed instructions, or:
# - Create database: createdb ehr_rag
# - Get Claude API key from console.anthropic.com
# - Create .env with DATABASE_URL and ANTHROPIC_API_KEY

# 3. Initialize database (one time)
python -m src.ingest ./fhir --init-db --sample 1

# 4. Ingest some data
python -m src.ingest ./fhir --sample 100

# 5. Ask a question
python -m src.main query "What conditions did the patient have?"
```

## Files You Need to Know

| File | Purpose |
|------|---------|
| `src/fhir_parser.py` | Parse FHIR bundles from Synthea JSON |
| `src/chunker.py` | Convert FHIR resources → natural language |
| `src/embeddings.py` | Generate embeddings (sentence-transformers) |
| `src/vector_store.py` | Vector storage in PostgreSQL (pgvector) |
| `src/retriever.py` | Semantic search interface |
| `src/generator.py` | Claude API with grounding |
| `src/ingest.py` | CLI for data ingestion |
| `src/main.py` | CLI for queries |
| `README.md` | Complete documentation |
| `SETUP.md` | Step-by-step setup guide |

## Architecture at a Glance

```
Synthea FHIR JSON
    ↓
fhir_parser.py (parse bundles, extract resources)
    ↓
chunker.py (convert to natural language chunks)
    ↓
embeddings.py (generate 384-dim embeddings)
    ↓
vector_store.py (store in PostgreSQL + pgvector)
    ↓
[Query] → retriever.py (semantic search)
    ↓
generator.py (Claude with grounding)
    ↓
Grounded answer + sources
```

## Key Concepts

**Resource-level chunks:** One chunk per clinical event (e.g., "Patient diagnosed with diabetes on 2024-01-15")

**Patient-summary chunks:** Consolidated view for broad questions (e.g., "Which patients have diabetes?")

**Metadata filtering:** Search by patient ID, resource type, or date alongside semantic similarity

**Grounding:** System prompt enforces that Claude only answers from provided context and explicitly refuses if info is missing

**Reference resolution:** FHIR resources reference each other. Parser handles per-resource-type field mappings (e.g., Condition.context vs Observation.encounter)

## Testing

### 1. Import check
```bash
python -c "from src.fhir_parser import FHIRBundle; print('✓ OK')"
```

### 2. Database check
```bash
python -c "from src.vector_store import VectorStore; vs = VectorStore(); print(f'Chunks: {vs.count_chunks()}'); vs.close()"
```

### 3. Ingestion test
```bash
python -m src.ingest ./fhir --sample 5
```

### 4. Retrieval test
```bash
python -m src.main query "What conditions?" --top-k 3
```

## Next Steps

1. **Set up PostgreSQL** (see SETUP.md)
2. **Get Claude API key** (console.anthropic.com)
3. **Create .env file** (copy .env.example, fill in values)
4. **Initialize database** (`python -m src.ingest ./fhir --init-db --sample 1`)
5. **Ingest sample** (`python -m src.ingest ./fhir --sample 100`)
6. **Test a query** (`python -m src.main query "test"`)
7. **Build evaluation set** (20-30 QA pairs from synthetic data)
8. **Add frontend** (FastAPI + simple UI)
9. **Add observability** (Grafana)

## Detailed Docs

- **README.md** — Full system documentation
- **SETUP.md** — Step-by-step setup with troubleshooting
- **PLAN.md** — Original project plan and architecture

## Questions?

Check the troubleshooting sections in SETUP.md or dive into the source code:
- Start with `src/fhir_parser.py` to understand FHIR parsing
- Then `src/chunker.py` for natural language generation
- Then `src/vector_store.py` for storage/retrieval
- Then `src/generator.py` for the grounding logic
