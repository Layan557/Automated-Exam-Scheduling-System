"""Dataset Validation CLI Command.

Validates cross-table relationships, foreign key integrity, and scheduling feasibility
across all processed and supplemental dataset files.

Usage:
    python scripts/validate_dataset.py
    python scripts/validate_dataset.py --processed-dir data/processed --supplemental-dir data/supplemental

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

import argparse
import os
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.data.combined_validator import CombinedDatasetValidator


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate relational and operational integrity of the processed exam scheduling dataset."
    )
    parser.add_argument(
        "--processed-dir",
        default="data/processed",
        help="Path to processed CSV directory (default: data/processed).",
    )
    parser.add_argument(
        "--supplemental-dir",
        default="data/supplemental",
        help="Path to supplemental CSV directory (default: data/supplemental).",
    )

    args = parser.parse_args()

    print("=" * 70)
    print(" PROJECT DATASET INTEGRITY & VALIDATION AUDIT")
    print("=" * 70)
    print(f" Processed Directory:    {args.processed_dir}")
    print(f" Supplemental Directory: {args.supplemental_dir}")
    print("-" * 70)

    validator = CombinedDatasetValidator(
        processed_dir=args.processed_dir,
        supplemental_dir=args.supplemental_dir,
    )

    report = validator.validate_all(raise_on_error=False)
    print(report.summary())
    print("=" * 70)

    if not report.is_valid:
        print(f"FAILED: Found {report.total_errors} critical validation error(s).", file=sys.stderr)
        sys.exit(1)
    else:
        print("SUCCESS: All cross-entity foreign keys and operational invariants verified.")
        sys.exit(0)


if __name__ == "__main__":
    main()
