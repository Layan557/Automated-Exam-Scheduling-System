"""Supplemental data generator for project-specific extensions.

Produces deterministic, reproducible synthetic datasets required by the University of Hail
examination scheduling project specifications:
1. Academic Levels (enforcing HC3)
2. Proctors / Invigilators (enforcing HC2 and SC3)
3. Proctor Slot Availability (enforcing HC6)

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

import csv
import os
import random
from typing import Dict, List, Optional
from app.data.itc_parser import ParsedDataset


class SupplementalDataGenerator:
    """Generates deterministic supplemental data for academic levels and proctoring."""

    def __init__(
        self,
        output_dir: str = "data/supplemental",
        seed: int = 42,
        num_academic_levels: int = 4,
        availability_ratio: float = 0.85,
    ) -> None:
        """Initialize generator.
        
        Args:
            output_dir: Destination directory for supplemental CSV files.
            seed: Fixed integer seed for deterministic pseudo-random generation.
            num_academic_levels: Number of academic levels/years (default: 4).
            availability_ratio: Target baseline probability that a proctor is available in a slot (default: 0.85).
        """
        self.output_dir = output_dir
        self.seed = seed
        self.num_academic_levels = num_academic_levels
        self.availability_ratio = availability_ratio

    def generate_and_save(self, dataset: ParsedDataset) -> Dict[str, str]:
        """Generate all supplemental datasets and save them to CSV.
        
        Args:
            dataset: Parsed benchmark instance providing exam and time slot IDs.
            
        Returns:
            Dictionary mapping entity names to created file paths.
        """
        os.makedirs(self.output_dir, exist_ok=True)

        created_files: Dict[str, str] = {}
        created_files["academic_levels"] = self.generate_academic_levels(dataset)
        proctor_ids = self._determine_proctor_ids(dataset)
        created_files["proctors"] = self.generate_proctors(dataset, proctor_ids)
        created_files["proctor_availability"] = self.generate_proctor_availability(dataset, proctor_ids)

        return created_files

    def generate_academic_levels(self, dataset: ParsedDataset) -> str:
        """Assign every examination to exactly one academic level (1..num_academic_levels).
        
        Uses a deterministic pseudo-random shuffle seeded by self.seed.
        """
        rng = random.Random(self.seed)
        out_path = os.path.join(self.output_dir, "academic_levels.csv")

        # Create balanced level distribution
        exam_ids = [e.exam_id for e in dataset.exams]
        # Assign in round-robin fashion over a shuffled order to guarantee equal cohort sizes
        shuffled_indices = list(range(len(exam_ids)))
        rng.shuffle(shuffled_indices)

        assignments: Dict[int, int] = {}
        for pos, original_idx in enumerate(shuffled_indices):
            e_id = exam_ids[original_idx]
            level = (pos % self.num_academic_levels) + 1
            assignments[e_id] = level

        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["exam_id", "academic_level"])
            for e_id in sorted(assignments.keys()):
                writer.writerow([e_id, assignments[e_id]])

        return out_path

    def _determine_proctor_ids(self, dataset: ParsedDataset) -> List[str]:
        """Determine a realistic proctor pool size based on exam count and room count."""
        # For small test instances (e.g. simple_set with 7 exams, 6 rooms): at least max(rooms, 5)
        # For full instances (e.g. set 1 with 607 exams, 7 rooms):
        # We need total proctor duty capacity >= total exams.
        # Average proctor duty = 10 exams. 607 / 10 = ~61. We provide 80 proctors.
        if dataset.exam_count <= 20:
            count = max(len(dataset.rooms), 6)
        else:
            count = max(len(dataset.rooms) * 4, int(dataset.exam_count / 8) + 10)

        return [f"P{i + 1:03d}" for i in range(count)]

    def generate_proctors(self, dataset: ParsedDataset, proctor_ids: List[str]) -> str:
        """Generate synthetic proctor records."""
        rng = random.Random(self.seed + 1)
        out_path = os.path.join(self.output_dir, "proctors.csv")

        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["proctor_id", "proctor_name", "max_exams"])
            for idx, pid in enumerate(proctor_ids):
                p_name = f"Proctor {idx + 1:03d}"
                # Realistic duty limit between 8 and 12 exams per proctor for larger instances, 3 for small
                if dataset.exam_count <= 20:
                    max_duty = 4
                else:
                    max_duty = rng.randint(8, 12)
                writer.writerow([pid, p_name, max_duty])

        return out_path

    def generate_proctor_availability(self, dataset: ParsedDataset, proctor_ids: List[str]) -> str:
        """Generate deterministic availability matrix for all proctors across all time slots.
        
        Guarantees that in every time slot, the number of available proctors >= number of rooms.
        """
        rng = random.Random(self.seed + 2)
        out_path = os.path.join(self.output_dir, "proctor_availability.csv")

        period_ids = [p.period_id for p in dataset.periods]
        min_proctors_needed = len(dataset.rooms)

        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["proctor_id", "time_slot_id", "available"])

            for slot_id in period_ids:
                slot_avail: Dict[str, int] = {}
                for pid in proctor_ids:
                    is_avail = 1 if rng.random() < self.availability_ratio else 0
                    slot_avail[pid] = is_avail

                # Feasibility Invariant Guarantee:
                # Ensure available count >= number of rooms in this slot
                available_count = sum(slot_avail.values())
                if available_count < min_proctors_needed:
                    unavailable_proctors = [pid for pid, a in slot_avail.items() if a == 0]
                    # Deterministically flip needed proctors to available
                    needed = min_proctors_needed - available_count
                    for pid in unavailable_proctors[:needed]:
                        slot_avail[pid] = 1

                for pid in proctor_ids:
                    writer.writerow([pid, slot_id, slot_avail[pid]])

        return out_path
