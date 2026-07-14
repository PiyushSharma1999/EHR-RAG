"""Convert FHIR resources to natural language chunks."""

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Any, Dict, List, Optional
from src.fhir_parser import FHIRBundle, FHIRResource, extract_coding_display


@dataclass
class Chunk:
    """A single chunk of text with metadata for retrieval."""
    id: str
    text: str
    patient_id: str
    resource_type: str
    date: Optional[str] = None
    encounter_id: Optional[str] = None
    codes: Optional[Dict[str, str]] = None  # system -> code mapping

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return asdict(self)


class ChunkGenerator:
    """Generates natural language chunks from FHIR resources."""

    @staticmethod
    def chunk_condition(cond: FHIRResource) -> Chunk:
        """Convert a Condition resource to a chunk."""
        data = cond.data
        date = cond.date or "unknown date"

        # Extract condition name
        condition_name = extract_coding_display(data.get("code"))
        if not condition_name:
            condition_name = "unknown condition"

        # Extract onset if available
        onset = data.get("onsetDateTime") or data.get("onsetAge", {}).get("value")

        status = data.get("clinicalStatus", {}).get("coding", [{}])[0].get("display", "active")

        text = f"Patient has {condition_name} (status: {status}, diagnosed {date})"
        if onset:
            text += f" with onset {onset}"
        text += "."

        codes = {}
        if "code" in data and "coding" in data["code"]:
            for coding in data["code"]["coding"]:
                codes[coding.get("system", "unknown")] = coding.get("code", "")

        return Chunk(
            id=cond.id,
            text=text,
            patient_id=cond.patient_id,
            resource_type="Condition",
            date=cond.date,
            encounter_id=cond.encounter_id,
            codes=codes or None,
        )

    @staticmethod
    def chunk_medication(med: FHIRResource) -> Chunk:
        """Convert a MedicationRequest resource to a chunk."""
        data = med.data
        date = med.date or "unknown date"

        # Extract medication name - could be reference or coding
        med_ref = data.get("medicationReference", {})
        med_coding = data.get("medicationCodeableConcept", {})

        medication_name = extract_coding_display(med_coding)
        if not medication_name and isinstance(med_ref, dict) and "reference" in med_ref:
            medication_name = med_ref["reference"].split("/")[-1]
        if not medication_name:
            medication_name = "unknown medication"

        # Extract dosage
        dosage_text = ""
        dosages = data.get("dosageInstruction", [])
        if dosages and isinstance(dosages, list) and len(dosages) > 0:
            dosage = dosages[0]
            if dosage and isinstance(dosage, dict):  # Handle empty dosage objects
                dose = dosage.get("doseAndRate", [{}])[0] if dosage.get("doseAndRate") else {}
                if isinstance(dose, dict) and "doseQuantity" in dose:
                    qty = dose["doseQuantity"].get("value", "")
                    unit = dose["doseQuantity"].get("unit", "")
                    if qty:
                        dosage_text = f"{qty} {unit}".strip()

                timing = dosage.get("timing", {}).get("repeat", {})
                if timing:
                    freq = timing.get("frequency", "")
                    period = timing.get("period", "")
                    if freq and period:
                        dosage_text += f", {freq} times per {period} {timing.get('periodUnit', 'day')}"

        status = data.get("status", "unknown")

        text = f"Prescribed {medication_name}"
        if dosage_text:
            text += f" at {dosage_text}"
        text += f" (status: {status}) on {date}."

        codes = {}
        if "medicationCodeableConcept" in data and "coding" in data["medicationCodeableConcept"]:
            for coding in data["medicationCodeableConcept"]["coding"]:
                codes[coding.get("system", "unknown")] = coding.get("code", "")

        return Chunk(
            id=med.id,
            text=text,
            patient_id=med.patient_id,
            resource_type="MedicationRequest",
            date=med.date,
            encounter_id=med.encounter_id,
            codes=codes or None,
        )

    @staticmethod
    def chunk_observation(obs: FHIRResource) -> Chunk:
        """Convert an Observation resource to a chunk."""
        data = obs.data
        date = obs.date or "unknown date"

        # Extract observation type
        obs_name = extract_coding_display(data.get("code"))
        if not obs_name:
            obs_name = "unknown observation"

        # Extract value - handle both simple and component observations
        value_text = ""
        if "valueQuantity" in data:
            val = data["valueQuantity"]
            value_text = f"{val.get('value', '')} {val.get('unit', '')}".strip()
        elif "valueCodeableConcept" in data:
            value_text = extract_coding_display(data["valueCodeableConcept"])
        elif "valueString" in data:
            value_text = data["valueString"]
        elif "component" in data:
            # Handle compound observations like Blood Pressure
            components = data["component"]
            values = []
            for comp in components:
                comp_name = extract_coding_display(comp.get("code"))
                comp_val = comp.get("valueQuantity", {})
                if comp_val:
                    values.append(f"{comp_name}: {comp_val.get('value', '')} {comp_val.get('unit', '')}")
            value_text = ", ".join(values)

        status = data.get("status", "final")

        text = f"Observation {obs_name}: {value_text} (status: {status}) on {date}."

        codes = {}
        if "code" in data and "coding" in data["code"]:
            for coding in data["code"]["coding"]:
                codes[coding.get("system", "unknown")] = coding.get("code", "")

        return Chunk(
            id=obs.id,
            text=text,
            patient_id=obs.patient_id,
            resource_type="Observation",
            date=obs.date,
            encounter_id=obs.encounter_id,
            codes=codes or None,
        )

    @staticmethod
    def chunk_procedure(proc: FHIRResource) -> Chunk:
        """Convert a Procedure resource to a chunk."""
        data = proc.data
        date = proc.date or "unknown date"

        proc_name = extract_coding_display(data.get("code"))
        if not proc_name:
            proc_name = "unknown procedure"

        status = data.get("status", "unknown")

        text = f"Procedure {proc_name} (status: {status}) performed on {date}."

        codes = {}
        if "code" in data and "coding" in data["code"]:
            for coding in data["code"]["coding"]:
                codes[coding.get("system", "unknown")] = coding.get("code", "")

        return Chunk(
            id=proc.id,
            text=text,
            patient_id=proc.patient_id,
            resource_type="Procedure",
            date=proc.date,
            encounter_id=proc.encounter_id,
            codes=codes or None,
        )

    @staticmethod
    def chunk_encounter(enc: FHIRResource) -> Chunk:
        """Convert an Encounter resource to a chunk."""
        data = enc.data
        date = enc.date or "unknown date"

        # Get encounter type
        enc_type = extract_coding_display(data.get("type", [{}])[0] if data.get("type") else {})
        if not enc_type:
            enc_type = "clinical encounter"

        # Check for reason (can be inline or via linked Condition)
        reason = data.get("reason", [])
        reason_text = ""
        if reason and isinstance(reason, list) and len(reason) > 0:
            reason_text = extract_coding_display(reason[0].get("coding"))

        status = data.get("status", "finished")

        text = f"Encounter: {enc_type} on {date} (status: {status})"
        if reason_text:
            text += f" for {reason_text}"
        text += "."

        return Chunk(
            id=enc.id,
            text=text,
            patient_id=enc.patient_id,
            resource_type="Encounter",
            date=enc.date,
        )


class PatientSummaryChunker:
    """Creates a summary chunk for each patient."""

    @staticmethod
    def generate_summary(bundle: FHIRBundle) -> List[Chunk]:
        """Generate patient-level summary chunks."""
        patient = bundle.get_patient()
        if not patient:
            return []

        patient_id = patient.id
        data = patient.data

        # Extract demographics
        name = ""
        if "name" in data and len(data["name"]) > 0:
            n = data["name"][0]
            name = " ".join(n.get("given", []) + [n.get("family", "")]).strip()

        birth_date = data.get("birthDate", "unknown date")
        gender = data.get("gender", "not specified")

        # Get condition list
        conditions = bundle.get_conditions()
        condition_list = [extract_coding_display(c.data.get("code")) for c in conditions]
        condition_list = [c for c in condition_list if c]  # Filter None values

        # Get medication list
        meds = bundle.get_medications()
        med_list = [extract_coding_display(m.data.get("medicationCodeableConcept", {})) for m in meds]
        med_list = [m for m in med_list if m]  # Filter None values

        # Build summary text
        text = f"Patient {name} (DOB: {birth_date}, Gender: {gender}). "

        if condition_list:
            text += f"Active conditions: {', '.join(condition_list)}. "

        if med_list:
            text += f"Current medications: {', '.join(med_list)}. "

        text += f"Total encounters: {len(bundle.get_encounters())}."

        summary_chunk = Chunk(
            id=f"{patient_id}_summary",
            text=text,
            patient_id=patient_id,
            resource_type="PatientSummary",
        )

        return [summary_chunk]


def generate_all_chunks(bundle: FHIRBundle) -> List[Chunk]:
    """Generate all chunks (resource-level + summary) from a bundle."""
    chunks = []

    # Resource-level chunks
    for cond in bundle.get_conditions():
        chunks.append(ChunkGenerator.chunk_condition(cond))

    for med in bundle.get_medications():
        chunks.append(ChunkGenerator.chunk_medication(med))

    for obs in bundle.get_observations():
        # Fold vitals together by encounter
        chunks.append(ChunkGenerator.chunk_observation(obs))

    for proc in bundle.get_procedures():
        chunks.append(ChunkGenerator.chunk_procedure(proc))

    for enc in bundle.get_encounters():
        chunks.append(ChunkGenerator.chunk_encounter(enc))

    # Patient summary
    chunks.extend(PatientSummaryChunker.generate_summary(bundle))

    return chunks
