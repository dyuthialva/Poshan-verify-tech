from datetime import date
from app import create_app
from app.extensions import db
from app.models.workflow import Exclusion
from app.models import Referral
from app.integrations.synthetic_generator import (
    generate_synthetic_dataset,
    load_synthetic_data_to_db,
)


def test_demo_workflow():
    app = create_app("testing", {"DEMO_DATE": "2026-12-31"})
    with app.app_context():
        load_synthetic_data_to_db(generate_synthetic_dataset())
        client = app.test_client()
        assert client.post("/api/auth/login", json={"role": "CDPO", "passcode": "demo-cdpo"}).status_code == 200

        def concerns():
            return client.get("/api/priorities").json["concerns"]

        rows = concerns()
        assert "Urgent" in rows[0]["reasons"]
        assert any("Growth" in x["reasons"] for x in rows)
        missed = [x for x in rows if "Missing" in x["reasons"]]
        for row, kind in zip(missed, ["inactive", "transfer", "exception"]):
            db.session.add(
                Exclusion(child_id=row["id"], kind=kind, start=date(2026, 12, 1))
            )
        db.session.commit()
        assert (
            len([x for x in concerns() if "Missing" in x["reasons"]]) == len(missed) - 3
        )
        case = client.post("/api/cases", json={"child_id": missed[-1]["id"]}).json

        def edit(action, **params):
            return client.patch(
                f"/api/cases/{case['id']}", json=dict(action=action, **params)
            )

        assert edit("Assign", role="ANM", due="2026-12-30").status_code == 200
        assert edit("Assessment", note="Contacted").status_code == 200
        assert edit("Refer", facility="PHC", reason="Review").status_code == 200
        assert client.get("/api/cases").json[0]["overdue"]
        assert edit("Status", status="Closed").status_code == 400
        Referral.query.one().notes = "Source administrative note"
        db.session.commit()
        assert edit("Close", note="Done").status_code == 400
        assert edit("Outcome", note=" ").status_code == 400
        assert edit("Outcome", note="Reviewed").status_code == 200
        assert edit("Close", note="Done").json["status"] == "Closed"
        assert len(client.get("/api/cases").json[0]["events"]) == 6
        assert client.post("/api/visits").json["created"] == 2
        v = client.get("/api/visits").json[0]
        m = v["options"][0]
        assert (
            client.post(
                f"/api/visits/{v['id']}/verify",
                json=dict(measurement_id=m["id"], kg=m["kg"] + 0.3, issue="Scale"),
            ).json["difference"]
            == 0.3
        )
