# EHR Semantic RAG System — Project Plan

## Goal
Build a Retrieval-Augmented Generation (RAG) system over synthetic Electronic Health Record (EHR) data. The system should let a user ask natural-language questions about patients (e.g. "which patients have diabetes and a recent hospitalization?" or "summarize John Smith's medication history") and get an answer grounded in the actual patient records, with sources shown.

## Dataset
Synthea-generated synthetic EHR data (FHIR-shaped JSON bundles). Each patient is a JSON file containing nested FHIR resources: Patient, Encounter, Condition, MedicationRequest, Observation, Immunization, Procedure, CarePlan, etc. Resources reference each other via internal UUIDs. Codes use SNOMED, LOINC, and RxNorm systems. This data is fully synthetic — no real patient data, no HIPAA concerns.

Source dataset: "Synthea Dataset Jsons - EHR" on Kaggle (search Kaggle for this title, or use the Synthea generator directly at https://github.com/synthetichealth/synthea to produce fresh data).

## Why this project
This is meant to be a portfolio piece demonstrating real RAG engineering (not just an LLM wrapper): domain-specific chunking, grounding/hallucination control, retrieval evaluation, and deployment with observability. It should tie into an existing Kubernetes cluster and observability stack the user has already built (see "Deployment" section).

## Data structure notes (verified)

- The dataset is organized into numbered subfolders (00, 01, 02...), each containing a batch of JSON files. ~983 files total, ~75 MB, one file per synthetic patient.
- Each file is a single FHIR `Bundle` resource (generated via the HAPI FHIR library), containing an `entry` array where each entry wraps one clinical resource.
- Resource types present: AllergyIntolerance, CarePlan, Claim, Condition, DiagnosticReport, Encounter, ExplanationOfBenefit, Goal, ImagingStudy, Immunization, MedicationRequest, MedicationAdministration, Observation, Organization, Patient, Practitioner, Procedure.
- Resources reference each other via `reference` fields (e.g. `"subject": {"reference": "Patient/abc123"}`). Non-Patient resources reference the Patient, and most also reference the specific `Encounter` they occurred during. Structurally, each patient file is a graph: one Patient at the center, Encounters branching off it, and Conditions/Observations/MedicationRequests/Procedures branching off specific Encounters.
- This reference structure is why naive flat/character-based chunking won't work — references need to be walked/resolved (patient → encounter → clinical events, in order) before chunking, so a chunk like "hypertension diagnosis" retains its date and encounter context.
- Coded fields (conditions = SNOMED-CT, labs/vitals = LOINC, medications = RxNorm) typically include `system`, `code`, and a human-readable `display` string. The `display` text can be used directly in NL chunk templates without a separate code-lookup table.
- Exact field-level structure can vary slightly depending on the Synthea version used to generate the file. Before writing the parser, pull and manually inspect one sample file rather than coding purely against the general FHIR schema.

### Real quirks confirmed from an actual sample file (handle these explicitly in the parser)
- **Reference field names are inconsistent by resource type.** `Encounter.patient` points to the Patient. `Condition.subject` points to the Patient, but `Condition.context` points to the Encounter. `Observation.subject` points to the Patient, and `Observation.encounter` points to the Encounter. Don't assume one generic "encounter ref" key — build a per-resource-type field map (e.g. `{"Condition": "context", "Observation": "encounter", "MedicationRequest": "context"}`).
- **Not every resource has an `id` or `fullUrl`.** `Immunization`, `Procedure`, `MedicationRequest`, and `CarePlan` entries observed had neither. Generate synthetic chunk IDs (e.g. `f"{patient_id}_{resource_type}_{index}"`) rather than relying on `resource.id` existing.
- **Vitals repeat at nearly every encounter** (Height, Weight, BMI, Blood Pressure, sometimes Temperature), each as a separate `Observation`. Consider folding all vitals from one encounter into a single "vitals at this visit" chunk rather than one chunk per vital, for better retrieval granularity.
- **Blood Pressure (and any compound observation) uses a `component` array**, not a top-level `valueQuantity` — each component has its own `code` and `valueQuantity` (e.g. systolic/diastolic). Plain observations use `valueQuantity` directly. The templating logic needs both code paths.
- **Some fields are malformed/empty** (e.g. a `MedicationRequest.dosageInstruction` observed as `[{}]`, an empty object). Parse defensively — check for missing/empty fields rather than assuming structure.
- **An encounter's "reason" appears two different ways**: sometimes as a full linked `Condition` resource (via `Condition.context` referencing the Encounter), other times as an inline `reason.coding` directly on the `Encounter` with no separate Condition entry at all. Check both when building an encounter's chunk.

## Architecture

### 1. Data ingestion & chunking (the hardest, most important part)
- Parse raw Synthea JSON bundles per patient.
- Do NOT chunk arbitrarily by character count — EHR data is structured, not prose, and naive chunking will cut facts apart from their dates/context.
- Build chunks at two granularities:
  1. **Resource-level chunks**: one chunk per clinical event, converted to a natural-language sentence via templating. Example: "On 2023-04-12, patient had an encounter for hypertension follow-up, prescribed lisinopril 10mg."
  2. **Patient-summary chunks**: one rolled-up chunk per patient combining demographics, condition list, and medication list, so broad questions ("which patients have diabetes") don't require sifting through every encounter-level chunk.
- Each chunk should carry metadata: `patient_id`, `resource_type`, `date`, and any relevant codes (SNOMED/LOINC/RxNorm).

### 2. Embedding + vector store
- Embed each chunk (sentence-transformers model locally, or an embedding API).
- Store in **pgvector** (Postgres extension) rather than a separate vector DB service — this keeps the structured data (if any) and vector data in one place and avoids running an extra service.
- Support metadata filtering (e.g. filter to a specific `patient_id` before doing semantic search) in addition to plain vector similarity search.

### 3. Retrieval
- Given a natural-language question, embed it and retrieve top-k relevant chunks.
- Apply metadata filters when the question implies them (a named patient, a date range, a resource type).
- Retrieve at both granularities (resource-level and patient-summary) and let the generation step decide what's relevant.

### 4. Generation with grounding
- Pass retrieved chunks + question to the LLM.
- Prompt it to answer **only** from the provided context.
- If the retrieved chunks don't contain the answer, the model should explicitly say "not found in records" rather than guessing — this is the most important behavior to get right for a healthcare-adjacent demo.
- Return the answer alongside the source chunks used, so the answer is inspectable/verifiable.

### 5. Evaluation
- Build a small eval set (20-30 question/answer pairs) with known ground truth from the synthetic data.
- Measure:
  - Retrieval quality: does the right chunk come back for a given question?
  - Answer faithfulness: is the generated answer actually supported by the retrieved chunks (no hallucination)?
- This eval loop is a first-class part of the project, not an afterthought.

### 6. API + frontend
- Backend: simple API (language of choice) that takes a question, runs retrieval, calls the LLM, returns the answer + sources.
- Frontend: minimal — text input, answer display, expandable source chunks, maybe a chart for aggregate questions. Not the focus of the project; keep it simple.

### 7. Observability
- Instrument and send metrics to a Grafana setup:
  - Retrieval latency
  - Chunk relevance / retrieval scores
  - Generation latency
  - LLM token usage
  - SQL/validation failure rate (n/a here since this is pure RAG, not text-to-SQL — omit unless a SQL layer is added later)

## Suggested build order
1. Parse Synthea JSON → generate resource-level and patient-summary text chunks.
2. Embed chunks, load into pgvector.
3. Basic retrieval — manually sanity-check that relevant chunks come back for hand-written test questions.
4. Wire up generation with grounding/refusal prompting.
5. Build the eval set; measure retrieval and answer quality.
6. Build frontend.
7. Wire up Grafana observability.

## Explicit non-goals (for this version)
- No text-to-SQL layer (that's a separate, later extension if desired).
- No real patient data — synthetic only.
- No fine-tuning — this is a retrieval + prompting project, not a model-training project.

## Notes for whoever picks this up
- The chunking/templating logic is the part most specific to this dataset and least copyable from a generic RAG tutorial — expect to spend real time here.
- Prioritize getting the grounding/refusal behavior right over polishing the frontend.
- The eval set should be built early enough to actually guide decisions, not bolted on at the end.