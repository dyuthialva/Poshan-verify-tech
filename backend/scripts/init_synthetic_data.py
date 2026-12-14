"""CLI script to generate the reproducible synthetic dataset and seed SQLite.

Usage (from backend/ directory):
    python scripts/init_synthetic_data.py --reset
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.integrations.synthetic_generator import (  # noqa: E402
    DEFAULT_SEED,
    generate_synthetic_dataset,
    load_synthetic_data_to_db,
    save_synthetic_files,
)
from app.models import AnganwadiCentre, Child, Measurement  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic Poshan Verify dataset and seed SQLite.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Random seed (default: 42)")
    parser.add_argument("--reset", action="store_true", help="Clear existing records before loading")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        dataset = generate_synthetic_dataset(seed=args.seed)
        paths = save_synthetic_files(dataset)
        db_counts = load_synthetic_data_to_db(dataset, reset=args.reset)

        print("Synthetic dataset generated (seed =", args.seed, ")")
        print("Saved operational files:")
        print(" -", paths["centres_csv"])
        print(" -", paths["children_csv"])
        print(" -", paths["measurements_csv"])
        print(" -", paths["referrals_csv"])
        print("Saved isolated evaluation files (not used by detection algorithms):")
        print(" -", paths["evaluation_labels_csv"])
        print(" -", paths["summary_json"])

        if db_counts.get("skipped"):
            print("Database already populated; pass --reset to reload.")

        print("\nDatabase record counts:")
        print(" - Anganwadi centres:", AnganwadiCentre.query.count())
        print(" - Children:", Child.query.count())
        print(" - Total measurement slots:", Measurement.query.count())
        print("   - Recorded measurements:", Measurement.query.filter_by(is_missing=False).count())
        print("   - Missing measurements:", Measurement.query.filter_by(is_missing=True).count())


if __name__ == "__main__":
    main()
