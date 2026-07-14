"""FHIR Bundle parser with domain-specific knowledge for Synthea data."""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FHIRResource:
    """Represents a FHIR resource with its metadata."""
    type: str
    id: str
    data: Dict[str, Any]
    patient_id: str
    encounter_id: Optional[str] = None
    date: Optional[str] = None


# Reference field mappings per resource type (handles FHIR's inconsistency)
ENCOUNTER_REF_FIELDS = {
    "Condition": "context",
    "Observation": "encounter",
    "MedicationRequest": "context",
    "Procedure": "context",
    "DiagnosticReport": "encounter",
    "CarePlan": "encounter",
    "ImagingStudy": "encounter",
}


def extract_reference_id(reference: Optional[Dict[str, Any]]) -> Optional[str]:
    """Extract ID from a FHIR reference object."""
    if not reference:
        return None
    if isinstance(reference, dict) and "reference" in reference:
        ref_str = reference["reference"]
        if "/" in ref_str:
            return ref_str.split("/")[-1]
    return None


def extract_date(resource: Dict[str, Any]) -> Optional[str]:
    """Extract date from various FHIR date fields."""
    for field in ["authoredOn", "issued", "effectiveDateTime", "onset", "recordedDate"]:
        if field in resource and resource[field]:
            return resource[field]
    return None


def extract_coding_display(coding_data: Any) -> Optional[str]:
    """Extract human-readable display from FHIR coding structures."""
    if isinstance(coding_data, dict):
        if "coding" in coding_data:
            codings = coding_data["coding"]
            if isinstance(codings, list) and len(codings) > 0:
                return codings[0].get("display", "")
        if "display" in coding_data:
            return coding_data["display"]
    return None


class FHIRBundle:
    """Parses and provides access to FHIR Bundle data."""

    def __init__(self, bundle_data: Dict[str, Any], patient_file: Optional[str] = None):
        self.bundle_data = bundle_data
        self.patient_file = patient_file
        self.resources: Dict[str, List[FHIRResource]] = {}
        self.patient_resource: Optional[FHIRResource] = None
        self.patient_id: Optional[str] = None
        self._parse_bundle()

    def _parse_bundle(self):
        """Parse bundle and organize resources by type."""
        if not self.bundle_data.get("entry"):
            return

        for entry in self.bundle_data["entry"]:
            resource_data = entry.get("resource", {})
            if not resource_data:
                continue

            resource_type = resource_data.get("resourceType")
            if not resource_type:
                continue

            # Extract or generate ID
            resource_id = resource_data.get("id")
            if not resource_id:
                # Generate synthetic ID (mentioned in plan as necessary)
                idx = len(self.resources.get(resource_type, []))
                resource_id = f"{self.patient_id or 'unknown'}_{resource_type}_{idx}"

            # Extract patient ID from Patient resource
            if resource_type == "Patient":
                self.patient_id = resource_id
                self.patient_resource = FHIRResource(
                    type="Patient",
                    id=resource_id,
                    data=resource_data,
                    patient_id=resource_id,
                )
                continue

            if resource_type not in self.resources:
                self.resources[resource_type] = []

            self.resources[resource_type].append(resource_data)

    def get_patient(self) -> Optional[FHIRResource]:
        """Get the Patient resource."""
        if not self.patient_resource and self.patient_id:
            patient_data = self.resources.get("Patient", [None])[0]
            if patient_data:
                self.patient_resource = FHIRResource(
                    type="Patient",
                    id=self.patient_id,
                    data=patient_data,
                    patient_id=self.patient_id,
                )
        return self.patient_resource

    def get_encounters(self) -> List[FHIRResource]:
        """Get all Encounter resources, with parsed data."""
        encounters = []
        for enc_data in self.resources.get("Encounter", []):
            enc_id = enc_data.get("id", f"{self.patient_id}_Encounter_{len(encounters)}")
            encounters.append(
                FHIRResource(
                    type="Encounter",
                    id=enc_id,
                    data=enc_data,
                    patient_id=self.patient_id,
                    date=extract_date(enc_data),
                )
            )
        return encounters

    def get_conditions(self) -> List[FHIRResource]:
        """Get all Condition resources."""
        conditions = []
        for cond_data in self.resources.get("Condition", []):
            cond_id = cond_data.get("id", f"{self.patient_id}_Condition_{len(conditions)}")
            encounter_id = extract_reference_id(cond_data.get("context"))
            conditions.append(
                FHIRResource(
                    type="Condition",
                    id=cond_id,
                    data=cond_data,
                    patient_id=self.patient_id,
                    encounter_id=encounter_id,
                    date=extract_date(cond_data),
                )
            )
        return conditions

    def get_medications(self) -> List[FHIRResource]:
        """Get all MedicationRequest resources."""
        meds = []
        for med_data in self.resources.get("MedicationRequest", []):
            med_id = med_data.get("id", f"{self.patient_id}_MedicationRequest_{len(meds)}")
            encounter_id = extract_reference_id(med_data.get("context"))
            meds.append(
                FHIRResource(
                    type="MedicationRequest",
                    id=med_id,
                    data=med_data,
                    patient_id=self.patient_id,
                    encounter_id=encounter_id,
                    date=extract_date(med_data),
                )
            )
        return meds

    def get_observations(self) -> List[FHIRResource]:
        """Get all Observation resources."""
        obs = []
        for obs_data in self.resources.get("Observation", []):
            obs_id = obs_data.get("id", f"{self.patient_id}_Observation_{len(obs)}")
            encounter_id = extract_reference_id(obs_data.get("encounter"))
            obs.append(
                FHIRResource(
                    type="Observation",
                    id=obs_id,
                    data=obs_data,
                    patient_id=self.patient_id,
                    encounter_id=encounter_id,
                    date=extract_date(obs_data),
                )
            )
        return obs

    def get_procedures(self) -> List[FHIRResource]:
        """Get all Procedure resources."""
        procs = []
        for proc_data in self.resources.get("Procedure", []):
            proc_id = proc_data.get("id", f"{self.patient_id}_Procedure_{len(procs)}")
            encounter_id = extract_reference_id(proc_data.get("context"))
            procs.append(
                FHIRResource(
                    type="Procedure",
                    id=proc_id,
                    data=proc_data,
                    patient_id=self.patient_id,
                    encounter_id=encounter_id,
                    date=extract_date(proc_data),
                )
            )
        return procs


def load_bundle_from_file(file_path: Path) -> FHIRBundle:
    """Load a FHIR Bundle from a JSON file."""
    with open(file_path, "r") as f:
        bundle_data = json.load(f)
    return FHIRBundle(bundle_data, patient_file=str(file_path))
