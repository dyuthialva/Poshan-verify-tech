from app.extensions import db


class Exclusion(db.Model):
    """Dated source exceptions. Open-ended inactive or transfer records are supported."""

    id = db.Column(db.Integer, primary_key=True)
    child_id = db.Column(db.Integer, db.ForeignKey("children.id"), nullable=False)
    kind = db.Column(db.String(20), nullable=False)
    start = db.Column(db.Date, nullable=False)
    end = db.Column(db.Date)


class CaseEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("follow_up_cases.id"), nullable=False)
    day = db.Column(db.Date, nullable=False)
    action = db.Column(db.String(24), nullable=False)
    detail = db.Column(db.Text, nullable=False)
