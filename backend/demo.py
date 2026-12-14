"""Isolated demo launcher. Never use DATABASE_URL for demo operations."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from app import create_app
from app.config import INSTANCE_DIR
from app.extensions import db
from app.integrations.synthetic_generator import (
    generate_synthetic_dataset,
    save_synthetic_files,
    load_synthetic_data_to_db,
)
from app.services.workflow import screening, update, generate, visits, verify

target = INSTANCE_DIR / "synthetic_demo.sqlite3"


def demo(path):
    return create_app(
        config_overrides=dict(
            SQLALCHEMY_DATABASE_URI="sqlite:///" + path.as_posix(),
            DEMO_DATE="2026-12-31",
            MOCK_TRACKER_DATA_DIR=INSTANCE_DIR / "demo_source",
            TRACKER_API_BASE_URL="",
            DEBUG=False,
        )
    )


def seed():
    data = generate_synthetic_dataset(seed=42)
    save_synthetic_files(
        data,
        synthetic_dir=INSTANCE_DIR / "demo_source",
        evaluation_dir=INSTANCE_DIR / "demo_labels",
    )
    load_synthetic_data_to_db(data)
    generate(42)
    visit = next(v for v in visits() if v["visit_type"] == "TARGETED")
    m = visit["options"][0]
    verify(
        visit["id"],
        dict(
            measurement_id=m["id"],
            kg=round(m["kg"] - 0.3, 2),
            issue="Scale zero offset observed",
        ),
    )
    rows = [r for r in screening()["concerns"] if r["rank"] == 3]
    for i, row in enumerate(rows[:2]):
        cid = update(dict(child_id=row["id"]))["id"]
        update(
            dict(action="Assign", role="ANM", person="Sector nurse", due="2026-12-29"),
            cid,
        )
        update(
            dict(
                action="Assessment",
                note="Home visit completed. Request independent review.",
            ),
            cid,
        )
        if i == 0:
            update(
                dict(
                    action="Close", note="Repeat measurement reviewed with caregiver."
                ),
                cid,
            )
        else:
            update(
                dict(action="Refer", facility="Sector PHC", reason="Follow-up review"),
                cid,
            )
            update(dict(action="Status", status="Outcome pending"), cid)


if __name__ == "__main__":
    if sys.argv[1:] == ["reset"]:
        INSTANCE_DIR.mkdir(exist_ok=True)
        if target.is_symlink():
            raise SystemExit("Refusing symlink")
        with TemporaryDirectory(dir=INSTANCE_DIR) as folder:
            path = Path(folder) / target.name
            with demo(path).app_context():
                seed()
                db.session.remove()
                db.engine.dispose()
            path.replace(target)
        print("Synthetic demo ready")
    elif len(sys.argv) == 1 and target.exists():
        demo(target).run(port=5000)
    else:
        raise SystemExit("Run python demo.py reset first, then python demo.py")
