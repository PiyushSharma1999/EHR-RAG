# EHR Semantic RAG System

A Retrieval-Augmented Generation system for healthcare data that allows natural language questions about synthetic EHR patient data with grounded answers and source citations.

## System Architecture

### High-Level Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          EHR Semantic RAG System                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  [Synthea FHIR]  →  [Parse]  →  [Chunk]  →  [Embed]  →  [Store in pgvector]│
│   Data (JSON)     (fhir_      (chunker)  (sentence-  (PostgreSQL +          │
│                    parser)                transformers) Vector Index)        │
│                                                                               │
│                              ↓                                                │
│                         [Query Input]                                         │
│                              ↓                                                │
│  [Retrieve] ← [Semantic Search + Filtering]  ←  [PostgreSQL Query]           │
│   Top-K chunks    (vector similarity +        (IVFFLAT index)                │
│   with metadata   patient/resource filters)                                  │
│                              ↓                                                │
│  [Generate Answer] ← [Claude API]  ←  [Build Context]                       │
│  (with grounding)  (enforce context-  (format chunks                         │
│                     only responses)   with metadata)                         │
│                              ↓                                                │
│                    [Answer + Sources]                                         │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Data Flow Diagram

```mermaid
graph TD
    A["Synthea FHIR<br/>(983 patient files)"] -->|JSON| B["FHIR Parser<br/>(fhir_parser.py)"]
    
    B -->|Structured Resources| C["Chunker<br/>(chunker.py)"]
    C -->|Resource-level chunks| D["Embedding<br/>(sentence-transformers)"]
    C -->|Patient-summary chunks| D
    
    D -->|384-dim vectors| E["Vector Store<br/>(pgvector)"]
    E -->|Persist| F["PostgreSQL<br/>Database"]
    
    G["User Question"] -->|Natural Language| H["Retriever<br/>(retriever.py)"]
    H -->|Embed query| D
    D -->|Query vector| E
    E -->|Top-K chunks<br/>+ metadata| I["Generator<br/>(generator.py)"]
    
    J["Claude API"] -->|Grounded response| I
    I -->|Answer + Sources| K["User Response<br/>(grounded & cited)"]
```

### Component Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                         DATA INGESTION LAYER                         │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌────────────────┐         ┌──────────────┐                        │
│  │ fhir_parser.py │────────→│  chunker.py  │                        │
│  │                │         │              │                        │
│  │ • Parse FHIR   │         │ • Resource   │                        │
│  │ • Extract refs │         │   chunks     │                        │
│  │ • Handle IDs   │         │ • Patient    │                        │
│  │ • Date extract │         │   summary    │                        │
│  └────────────────┘         └──────────────┘                        │
│                                     │                                 │
└─────────────────────────────────────┼──────────────────────────────┘
                                      │
┌─────────────────────────────────────┼──────────────────────────────┐
│                      VECTORIZATION LAYER                           │
├─────────────────────────────────────┼──────────────────────────────┤
│                                      │                               │
│      ┌──────────────────────────────┼────────────────────┐         │
│      │         ingest.py            │                    │         │
│      │                              ↓                    │         │
│      │     ┌──────────────────┐    ┌────────────────┐   │         │
│      │     │  embeddings.py   │    │ vector_store   │   │         │
│      │     │  (batch embed)   │───→│ .py (pgvector) │   │         │
│      │     │                  │    │                │   │         │
│      │     │ • Sentence-      │    │ • Store chunks │   │         │
│      │     │   transformers   │    │ • Create index │   │         │
│      │     │ • GPU support    │    │ • Metadata     │   │         │
│      │     │ • Batch proc.    │    │ • Filtering    │   │         │
│      │     └──────────────────┘    └────────┬───────┘   │         │
│      │                                      ↓            │         │
│      │                        ┌──────────────────────┐   │         │
│      │                        │  PostgreSQL + Vector │   │         │
│      │                        │  Index (IVFFLAT)     │   │         │
│      │                        └──────────────────────┘   │         │
│      └──────────────────────────────────────────────────┘         │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│                       RETRIEVAL & GENERATION LAYER                   │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────┐  ┌────────────┐ │
│  │ main.py     │→ │ retriever.py │→ │generator.py│→ │ Claude API │ │
│  │             │  │              │  │            │  │            │ │
│  │ • CLI       │  │ • Embed query│  │ • Format   │  │ • Answer   │ │
│  │ • Question  │  │ • Search vec │  │   context  │  │ • Grounded │ │
│  │ • Top-K     │  │ • Filter MD  │  │ • Prompt   │  │ • Cited    │ │
│  │ • Patient ID│  │ • Score rank │  │ • Enforce  │  │            │ │
│  └─────────────┘  └──────────────┘  └────────────┘  └────────────┘ │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

### Module Dependencies

```
Synthea FHIR JSON Files
        ↓
    fhir_parser.py
        ├→ FHIRBundle (parse)
        ├→ FHIRResource (dataclass)
        └→ Helper functions
            ↓
        chunker.py
        ├→ Chunk (dataclass)
        ├→ ChunkGenerator (per-resource logic)
        └→ PatientSummaryChunker
            ↓
        ingest.py (orchestration)
        ├→ embeddings.py (EmbeddingModel)
        └→ vector_store.py (VectorStore)
            ├→ PostgreSQL
            └→ pgvector index
                ↓
        retriever.py (search interface)
        ├→ embeddings.py (encode query)
        ├→ vector_store.py (search)
        └→ Main loop
            ├→ generator.py (format context)
            └→ Claude API (LLM)
                ↓
            User Response
```

### Deployment Architecture (Docker)

```
┌────────────────────────────────────────────────────────────────┐
│                    Local Development                            │
├────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Your Machine                       Docker Host                 │
│  ┌──────────────────┐               ┌──────────────────────┐   │
│  │  Python App      │               │ PostgreSQL + pgvector│   │
│  │                  │──────────────→│                      │   │
│  │ • fhir_parser    │  TCP 5432     │ • Vector store       │   │
│  │ • chunker        │               │ • IVFFLAT index      │   │
│  │ • retriever      │               │ • Chunk data         │   │
│  │ • generator      │               └──────────────────────┘   │
│  └──────────────────┘                                            │
│  (runs locally)                     (docker-compose)             │
│                                                                  │
└────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────┐
│              Full Containerized Stack                            │
├────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Docker Network: ehr-rag-network                                │
│  ┌──────────────┐              ┌──────────────┐               │
│  │  Python App  │              │  PostgreSQL  │               │
│  │  Container   │──(TCP 5432)──→│  Container  │               │
│  │              │              │              │               │
│  │ • Ingest     │              │ • pgvector   │               │
│  │ • Query CLI  │              │ • Volumes    │               │
│  │ • Volumes    │              │ • Init SQL   │               │
│  └──────────────┘              └──────────────┘               │
│                                                                  │
│  Mounted Volumes:                                                │
│  • fhir/              (read-only FHIR data)                     │
│  • postgres_data/     (persistent database)                     │
│  • .env               (configuration)                            │
│                                                                  │
└────────────────────────────────────────────────────────────────┘
```

### Data Schema (PostgreSQL)

```sql
CREATE TABLE chunks (
    id TEXT PRIMARY KEY,
    text TEXT NOT NULL,
    embedding vector(384),           -- 384-dim embeddings
    patient_id TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    date TEXT,
    encounter_id TEXT,
    codes JSONB,                     -- {system: code} mapping
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_patient_id ON chunks(patient_id);
CREATE INDEX idx_resource_type ON chunks(resource_type);
CREATE INDEX idx_date ON chunks(date);
CREATE INDEX idx_embedding ON chunks USING ivfflat (
    embedding vector_cosine_ops
) WITH (lists = 100);
```

### Chunking Strategy

Unlike naive character-based chunking, the system uses **domain-aware chunking** that preserves clinical context:

```
FHIR Bundle (Patient)
    │
    ├── Patient Resource
    │   └→ CHUNK: "Patient demographics and baseline conditions"
    │
    ├── Encounter #1 (2024-01-15)
    │   ├── Condition: Hypertension
    │   │   └→ CHUNK: "Patient diagnosed with hypertension on 2024-01-15"
    │   ├── Observation: BP 160/95
    │   │   └→ CHUNK: "Blood pressure 160/95 recorded on 2024-01-15"
    │   └── Medication: Lisinopril 10mg
    │       └→ CHUNK: "Prescribed lisinopril 10mg daily on 2024-01-15"
    │
    ├── Encounter #2 (2024-02-20)
    │   ├── Observation: BP 145/90
    │   │   └→ CHUNK: "Blood pressure 145/90 recorded on 2024-02-20"
    │   └── Observation: Lab result...
    │       └→ CHUNK: "Lab result..."
    │
    └── Patient Summary
        └→ CHUNK: "Patient demographics: DOB 1950, conditions: Hypertension, Diabetes..."

Result: ~20-50 chunks per patient instead of arbitrary text splits
```

**Benefits:**
- Each chunk has complete semantic meaning
- Metadata (date, encounter, resource type) is accurate and useful for filtering
- Retrieval can find exact clinical events, not sentence fragments
- Generation receives well-structured context

## Build Process

The system is built in stages:

1. **Data Ingestion** — Parse FHIR bundles, chunk resources into natural language text
2. **Vectorization** — Generate embeddings with sentence-transformers, store in pgvector  
3. **Retrieval** — Semantic search with metadata filtering (patient, resource type)
4. **Generation** — Claude API with grounding prompts to ensure hallucination-free answers
5. **Evaluation** — Measure retrieval quality and answer accuracy
6. **Frontend** — Web interface for queries and result exploration
7. **Observability** — Grafana dashboards for monitoring

## Setup

### Prerequisites

- Python 3.9+
- PostgreSQL 14+ with pgvector extension
- Claude API key (for generation)

### Environment Setup

1. **Create virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your settings:
   # - DATABASE_URL: PostgreSQL connection string
   # - ANTHROPIC_API_KEY: Your Claude API key
   # - EMBEDDING_DEVICE: "cpu" or "cuda" (for GPU)
   ```

### Database Setup

1. **Create PostgreSQL database:**
   ```bash
   createdb ehr_rag
   ```

2. **Initialize tables:**
   ```bash
   python -m src.ingest ./fhir --init-db --sample 1
   ```
   This will create the schema and process a single sample file to verify setup.

## Usage

### 1. Ingest FHIR Data

Process Synthea-generated FHIR bundles and load them into the vector store:

```bash
# Ingest all FHIR files
python -m src.ingest ./fhir --batch-size 32

# Or process only first N files (for testing)
python -m src.ingest ./fhir --sample 100

# Initialize database on first run
python -m src.ingest ./fhir --init-db
```

Options:
- `--batch-size`: Number of chunks to embed at once (default: 32)
- `--sample`: Process only first N files
- `--model`: Embedding model (default: all-MiniLM-L6-v2)
- `--db-url`: Database URL override

### 2. Query the System

Ask natural language questions about patient records:

```bash
# Ask a question
python -m src.main query "What medications is the patient taking?"

# Filter to specific patient (if patient_id is known)
python -m src.main query "What conditions does patient X have?" --patient-id X

# Retrieve more context
python -m src.main query "Recent lab results?" --top-k 10
```

#### Example Query Flow

```
User Question: "What medications is the patient currently taking?"

    ↓ [main.py - Parse CLI args]

    ↓ [embeddings.py - Embed query into 384-dim vector]
    Query vector: [-0.12, 0.45, 0.08, ...]

    ↓ [vector_store.py - Search IVFFLAT index]
    SELECT * FROM chunks 
    ORDER BY embedding <-> query_vector 
    LIMIT 5

    ↓ [Retrieve chunks with metadata]
    [1] Resource Type: Medication
        Patient ID: p-12345
        Date: 2024-02-20
        Similarity: 0.89
        Text: "Patient prescribed lisinopril 10mg daily"

    [2] Resource Type: Medication
        Patient ID: p-12345
        Date: 2024-01-15
        Similarity: 0.85
        Text: "Patient prescribed metformin 500mg twice daily"

    [3] Resource Type: Observation
        Patient ID: p-12345
        Date: 2024-02-15
        Similarity: 0.72
        Text: "Lab work confirms treatment with both medications"
    
    [More chunks...]

    ↓ [generator.py - Format context & call Claude]
    
    System prompt: "Answer ONLY from provided context. 
                   Refuse if insufficient information."
    
    User message: "What medications is the patient taking?
                   
                   Context from records:
                   [1] Patient prescribed lisinopril 10mg daily
                   [2] Patient prescribed metformin 500mg twice daily
                   [3] Lab work confirms treatment with both medications"

    ↓ [Claude API - Process with grounding]

    ↓ [Return grounded answer]

    Answer: "According to the patient records, the patient is 
             currently taking two medications:
             1. Lisinopril 10mg daily (prescribed 2024-02-20)
             2. Metformin 500mg twice daily (prescribed 2024-01-15)"
    
    Sources: [Chunks 1, 2, 3 with full metadata and similarity scores]
```

### 3. Ingestion Pipeline Details

The ingestion pipeline:

1. **Parse FHIR** — Reads Synthea JSON bundles, handles reference resolution
2. **Chunk** — Converts each clinical event (condition, medication, observation, etc.) into natural language
   - Resource-level chunks: one chunk per clinical event (e.g., "Patient was diagnosed with...")
   - Patient summary: consolidated view of patient demographics and history
3. **Embed** — Generates embeddings using sentence-transformers (384-dim)
4. **Store** — Stores chunks + embeddings + metadata in pgvector

### 4. Retrieval with Filtering

The retriever supports:
- Semantic similarity search
- Patient ID filtering
- Resource type filtering (Condition, Observation, Medication, etc.)

```python
from src.retriever import Retriever
from src.vector_store import VectorStore
from src.embeddings import EmbeddingModel

retriever = Retriever(
    VectorStore(),
    EmbeddingModel()
)

# Semantic search with optional metadata filtering
chunks = retriever.retrieve(
    "What conditions does this patient have?",
    top_k=5,
    patient_id="patient-123",
    resource_types=["Condition", "Observation"]
)
```

### 5. Generation with Grounding

The generator enforces strict grounding:
- **Refusal**: If context doesn't answer the question, explicitly refuses
- **Citation**: All answers reference specific chunks
- **Conservative**: Doesn't infer or assume beyond documentation

```python
from src.generator import generate_answer

answer, sources = generate_answer(
    "What medications is the patient taking?",
    retrieved_chunks=chunks
)
```

## Project Structure

```
src/
├── config.py              # Configuration and environment
├── fhir_parser.py         # Parse Synthea FHIR bundles
├── chunker.py             # Convert FHIR → natural language chunks
├── embeddings.py          # Generate embeddings (sentence-transformers)
├── vector_store.py        # pgvector storage and retrieval
├── retriever.py           # Semantic search interface
├── generator.py           # Claude-based answer generation with grounding
├── ingest.py              # CLI for data ingestion
└── main.py                # Main CLI for queries

fhir/                       # Synthea-generated FHIR bundles (organized by patient hash)
```

## Key Design Decisions

### Domain-Specific Chunking
Rather than naive character-based chunking, each clinical event (diagnosis, medication, lab result) becomes a chunk. This preserves context and enables fine-grained retrieval.

### Dual-Granularity Chunks
- **Resource-level**: One chunk per clinical event
- **Patient-summary**: Consolidated patient history for broad questions

### Metadata Filtering
Chunks include patient_id, resource_type, and dates, enabling filtered retrieval alongside semantic search.

### Reference Resolution

FHIR resources reference each other via UUIDs (e.g., Conditions reference Encounters). The challenge: **reference field names are inconsistent by resource type**, making naive parsing fail.

```
FHIR Bundle Structure (reference inconsistency):

Patient (ID: p123)
    │
    ├─ Condition (ID: c456)
    │   └─ "context": {"reference": "Encounter/e789"}  ← Field: "context"
    │
    ├─ Observation (ID: obs101)
    │   └─ "encounter": {"reference": "Encounter/e789"}  ← Field: "encounter"
    │
    ├─ MedicationRequest (ID: med202)
    │   └─ "context": {"reference": "Encounter/e789"}  ← Field: "context"
    │
    └─ Encounter (ID: e789)
        ├─ "subject": {"reference": "Patient/p123"}
        └─ "date": "2024-01-15"

Solution: Per-resource-type field mappings in parser:

    ENCOUNTER_REF_FIELDS = {
        "Condition": "context",           # Condition refs encounter via "context"
        "Observation": "encounter",       # Observation refs encounter via "encounter"
        "MedicationRequest": "context",
        "Procedure": "context",
        "DiagnosticReport": "encounter",
        "CarePlan": "encounter",
        "ImagingStudy": "encounter",
    }

Result: Parser correctly links each resource to its encounter and dates,
preserving the clinical timeline for chunk generation.
```

### Hallucination Control
The generation prompt explicitly instructs Claude to:
1. Answer ONLY from provided context
2. Refuse if information is insufficient
3. Always cite supporting records

## Testing

### Manual Sanity Check
Test retrieval on known questions:

```bash
# First, check what's in the database
python -c "
from src.vector_store import VectorStore
vs = VectorStore()
print(f'Total chunks: {vs.count_chunks()}')
vs.close()
"

# Then test a query
python -m src.main query "What conditions does the patient have?" --top-k 5
```

### Evaluation
TODO: Build evaluation set with 20-30 hand-written question/answer pairs and measure:
- Retrieval precision/recall
- Answer correctness
- Hallucination rate

## Next Steps

1. ✅ Implement data ingestion and chunking (Step 1-3)
2. ✅ Wire up generation with grounding (Step 4)
3. 🔲 Build evaluation set with 20-30 QA pairs (Step 5)
4. 🔲 Build web frontend (Step 6)
5. 🔲 Wire up Grafana observability (Step 7)
6. 🔲 Deploy to Kubernetes with observability stack

## Troubleshooting

### Database Connection Failed
- Ensure PostgreSQL is running
- Check DATABASE_URL in .env
- Verify pgvector extension is installed: `CREATE EXTENSION vector;`

### Embedding Takes Too Long
- Use GPU by setting `EMBEDDING_DEVICE=cuda`
- Reduce batch size or sample smaller dataset
- Consider smaller embedding model (e.g., all-MiniLM-L6-v2 is already small)

### No Results for Queries
- Verify data was ingested: `python -m src.main query "test" --top-k 1`
- Check if patient_id filter is too restrictive
- Try broader query or increase `--top-k`

### Claude API Errors
- Verify ANTHROPIC_API_KEY is set
- Check API key is valid at https://console.anthropic.com
- Ensure account has sufficient credits

## References

- [FHIR Specification](https://www.hl7.org/fhir/)
- [Synthea Data Generator](https://github.com/synthetichealth/synthea)
- [pgvector Documentation](https://github.com/pgvector/pgvector)
- [Sentence Transformers](https://www.sbert.net/)
- [Claude API Docs](https://docs.anthropic.com/)
