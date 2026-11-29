"""End-to-End Dataset Build and Transformation Pipeline.

Executes the complete reproducible data pipeline:
1. Parse Raw ITC 2007 benchmark instance (.exam file)
2. Perform rigorous semantic and boundary validation on raw data
3. Transform raw entities into canonical relational CSV/JSON tables
4. Generate deterministic, reproducible supplemental data (Academic Levels, Proctors, Availability)
5. Run cross-table relational and constraint validation on final output
6. Persist build metadata and execution summary

Usage:
    python scripts/build_dataset.py
    python scripts/build_dataset.py --instance data/raw/itc2007/exam_comp_set1.exam --seed 42
    python scripts/build_dataset.py --instance data/raw/itc2007/simple_set.exam --seed 42

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

import argparse
import os
import sys
import time

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.data.combined_validator import CombinedDatasetValidator
from app.data.itc_parser import ITCParser
from app.data.supplemental_generator import SupplementalDataGenerator
from app.data.transformers import DataTransformer
from app.data.validators import RawDataValidator


def build_dataset(
    instance_path: str = "data/raw/itc2007/exam_comp_set1.exam",
    processed_dir: str = "data/processed",
    supplemental_dir: str = "data/supplemental",
    seed: int = 42,
    num_academic_levels: int = 4,
    availability_ratio: float = 0.85,
) -> bool:
    """Execute end-to-end dataset build pipeline."""
    start_time = time.time()
    print("=" * 70)
    print(" REPRODUCIBLE DATASET BUILD PIPELINE")
    print("=" * 70)
    print(f" Source Instance:        {instance_path}")
    print(f" Processed Output Dir:   {processed_dir}")
    print(f" Supplemental Output Dir:{supplemental_dir}")
    print(f" Fixed Random Seed:      {seed}")
    print(f" Academic Levels:        {num_academic_levels}")
    print("-" * 70)

    # Step 1: Parse Raw File
    print("[1/5] Parsing raw ITC 2007 benchmark file...")
    parser = ITCParser(strict=True)
    try:
        dataset = parser.parse_file(instance_path)
        print(f"      Parsed successfully: {dataset.exam_count} exams, {dataset.period_count} periods, {dataset.room_count} rooms, {len(dataset.unique_students):,} students.")
    except Exception as e:
        print(f"ERROR: Failed to parse raw benchmark file: {e}", file=sys.stderr)
        return False

    # Step 2: Validate Raw Dataset
    print("[2/5] Running raw semantic and boundary validation...")
    raw_validator = RawDataValidator()
    report = raw_validator.validate(dataset)
    if not report.is_valid:
        print(f"ERROR: Raw validation failed with {report.total_errors} errors:", file=sys.stderr)
        for err in report.errors:
            print(f"  - [{err.category}] {err.message}", file=sys.stderr)
        return False
    print("      Raw semantic integrity checks PASSED.")

    # Step 3: Transform & Save Canonical Processed Tables
    print("[3/5] Transforming into canonical relational representations...")
    transformer = DataTransformer(output_dir=processed_dir)
    proc_files = transformer.transform_and_save(dataset)
    for name, path in proc_files.items():
        print(f"      Created: {path}")

    # Step 4: Generate Supplemental Datasets
    print("[4/5] Generating deterministic supplemental institutional data...")
    supp_gen = SupplementalDataGenerator(
        output_dir=supplemental_dir,
        seed=seed,
        num_academic_levels=num_academic_levels,
        availability_ratio=availability_ratio,
    )
    supp_files = supp_gen.generate_and_save(dataset)
    for name, path in supp_files.items():
        print(f"      Created: {path}")

    # Step 5: Run Combined Relational Validation
    print("[5/5] Performing cross-entity relational and operational validation...")
    comb_validator = CombinedDatasetValidator(
        processed_dir=processed_dir,
        supplemental_dir=supplemental_dir,
    )
    final_report = comb_validator.validate_all(raise_on_error=False)
    if not final_report.is_valid:
        print(f"ERROR: Combined dataset validation failed:", file=sys.stderr)
        print(final_report.summary(), file=sys.stderr)
        return False
    print("      All relational foreign keys and operational invariants PASSED.")

    elapsed = time.time() - start_time
    print("-" * 70)
    print(f"BUILD COMPLETED SUCCESSFULLY in {elapsed:.2f} seconds.")
    print("=" * 70)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build and validate the complete canonical dataset from an ITC 2007 benchmark instance."
    )
    parser.add_argument(
        "--instance",
        default="data/raw/itc2007/exam_comp_set1.exam",
        help="Path to source ITC 2007 instance (default: data/raw/itc2007/exam_comp_set1.exam).",
    )
    parser.add_argument(
        "--processed-dir",
        default="data/processed",
        help="Destination directory for processed CSV files (default: data/processed).",
    )
    parser.add_argument(
        "--supplemental-dir",
        default="data/supplemental",
        help="Destination directory for supplemental CSV files (default: data/supplemental).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Fixed random seed for deterministic generation (default: 42).",
    )
    parser.add_argument(
        "--levels",
        type=int,
        default=4,
        help="Number of academic levels (default: 4).",
    )

    args = parser.parse_args()
    success = build_dataset(
        instance_path=args.instance,
        processed_dir=args.processed_dir,
        supplemental_dir=args.supplemental_dir,
        seed=args.seed,
        num_academic_levels=args.levels,
    )
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
