from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Institution(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))

    faculty_score = db.Column(db.Float)
    infrastructure_score = db.Column(db.Float)
    performance_score = db.Column(db.Float)

    approval_probability = db.Column(db.Float)   # ⭐ important

    status = db.Column(db.String(20))