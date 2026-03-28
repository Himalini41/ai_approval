from PIL import Image
import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from config import Config
from models import db, Institution
from ai_model import load_or_train
import numpy as np
import pdfkit
import pandas as pd 
from models import db, Institution
from ai_model import load_or_train
import matplotlib.pyplot as plt
import time   # ✅ ADD THIS
# ================= SUBMIT =================
from PyPDF2 import PdfReader   # ADD THIS AT TOP

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = "supersecretkey"

db.init_app(app)

with app.app_context():
    db.create_all()

# Load trained model (Excel-based if available)
model = load_or_train()


# ================= IMAGE CHECK =================
def check_image_real(filepath):
    try:
        if os.path.getsize(filepath) < 5000:
            return "Fake"

        img = Image.open(filepath)

        if img.width < 300 or img.height < 300:
            return "Fake"

        return "Real"
    except:
        return "Fake"


# ================= SCORE CONVERSION =================
def convert_to_score(status, base_score):
    return base_score if status == "Real" else 40


# ================= LOGIN =================
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if username == "admin" and password == "123":
            session['user'] = username
            return redirect(url_for('dashboard'))
        else:
            flash("❌ Invalid Credentials")
            return redirect(url_for('login'))

    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))

    institutions = Institution.query.all()

    return render_template(
        'dashboard.html',
        institutions=institutions,
        bar_graph=session.get('bar_graph'),
        pie_graph=session.get('pie_graph')
    )

# ================= REPORT =================
@app.route('/report')
def report():
    if 'user' not in session:
        return redirect(url_for('login'))

    institutions = Institution.query.all()

    # Separate approved & rejected
    approved = [i for i in institutions if i.status == "Approved"]
    rejected = [i for i in institutions if i.status == "Rejected"]

    return render_template(
        'report.html',
        approved=approved,
        rejected=rejected
    )

@app.route('/submit', methods=['GET', 'POST'])
def submit():
    if 'user' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':

        name = request.form.get('name')

        inst_file = request.files.get('inst_file')
        faculty_file = request.files.get('faculty_file')
        performance_file = request.files.get('performance_file')

        print("FILES DEBUG:", inst_file, faculty_file, performance_file)

        # ✅ VALIDATION
        if not name or not inst_file or not faculty_file or not performance_file:
            flash("⚠️ Upload all Excel files")
            return redirect(url_for('submit'))

        # ✅ SAVE FILES
        folder = "uploads"
        os.makedirs(folder, exist_ok=True)

        inst_path = os.path.join(folder, inst_file.filename)
        faculty_path = os.path.join(folder, faculty_file.filename)
        performance_path = os.path.join(folder, performance_file.filename)

        inst_file.save(inst_path)
        faculty_file.save(faculty_path)
        performance_file.save(performance_path)

        try:
            # ================= READ EXCEL =================
            inst_df = pd.read_excel(inst_path)
            faculty_df = pd.read_excel(faculty_path)
            perf_df = pd.read_excel(performance_path)
            # ✅ CLEAN COLUMN NAMES (REMOVE SPACES)
            faculty_df.columns = faculty_df.columns.str.strip()
            perf_df.columns = perf_df.columns.str.strip()

            # ✅ FILL MISSING VALUES
            faculty_df = faculty_df.fillna(0)
            perf_df = perf_df.fillna(0)
            print(inst_df.head())
            print(faculty_df.head())
            print(perf_df.head())
            # Convert all columns to numeric (force)
            numeric_df = faculty_df.apply(pd.to_numeric, errors='coerce')

            # Fill missing values
            numeric_df = numeric_df.fillna(0)

            print("Rows:", numeric_df.shape[0])
            print("Columns:", numeric_df.shape[1])
            print(numeric_df)

            # Calculate score
            faculty_score = numeric_df.mean().mean()
            pass_p = perf_df.get("Pass_Percentage", pd.Series([0])).mean()
            placement = perf_df.get("Placement_Percentage", pd.Series([0])).mean()
            research = perf_df.get("Research_Publications", pd.Series([0])).mean()

            performance_score = (pass_p*0.4 + placement*0.4 + research*0.2)

            # Institution Score
            institution_score = 85   # fixed

        except Exception as e:
            print("Excel Error:", e)
            flash("❌ Error reading Excel file")
            return redirect(url_for('submit'))

        # ================= AI MODEL =================
        input_data = np.array([[faculty_score, institution_score, performance_score]])
        prediction = model.predict(input_data)
        prob = float(prediction[0][0])   # ✅ get probability
        status = "Approved" if prob > 0.5 else "Rejected"
        # ================= SAVE DB =================
        new_inst = Institution(
            name=name,
            faculty_score=faculty_score,
            infrastructure_score=institution_score,
            performance_score=performance_score,
            approval_probability=prob,   
            status=status
        )

        db.session.add(new_inst)
        db.session.commit()
        # ================= GRAPH GENERATION =================

        institutions = Institution.query.all()

        names = [i.name for i in institutions]
        scores = [
            (i.faculty_score + i.infrastructure_score + i.performance_score)/3
            for i in institutions
        ]

        # ================= GRAPH GENERATION =================

        institutions = Institution.query.all()

        names = [i.name for i in institutions]
        faculty_scores = [i.faculty_score for i in institutions]
        performance_scores = [i.performance_score for i in institutions]

        # -------- BAR CHART --------
        plt.figure()
        x = range(len(names))

        plt.bar(x, faculty_scores)
        plt.bar(x, performance_scores, bottom=faculty_scores)

        plt.xticks(x, names, rotation=45)
        plt.title("Faculty vs Performance Scores")
        plt.tight_layout()

        bar_file = f"static/bar_{int(time.time())}.png"
        plt.savefig(bar_file)
        plt.close()

        # -------- PIE CHART --------
        latest = institutions[-1]

        labels = ['Faculty', 'Institution', 'Performance']
        sizes = [
            latest.faculty_score,
            latest.infrastructure_score,
            latest.performance_score
        ]

        plt.figure()
        plt.pie(sizes, labels=labels, autopct='%1.1f%%')
        plt.title("Score Distribution")

        pie_file = f"static/pie_{int(time.time())}.png"
        plt.savefig(pie_file)
        plt.close()

        # SAVE PATH
        session['bar_graph'] = bar_file
        session['pie_graph'] = pie_file
        flash(f"✅ Done: {status}")
        return redirect(url_for('dashboard'))

    return render_template('submit.html')
# ================= PDF GENERATION =================
@app.route('/generate_pdf/<int:id>')
def generate_pdf(id):
    if 'user' not in session:
        return redirect(url_for('login'))

    inst = Institution.query.get_or_404(id)

    rendered = render_template(
        "report.html",
        name=inst.name,
        faculty=inst.faculty_score,
        infra=inst.infrastructure_score,
        performance=inst.performance_score,
        status=inst.status,
        bar_graph=session.get('bar_graph'),
        pie_graph=session.get('pie_graph')
    )

    pdf = pdfkit.from_string(rendered, False)

    return pdf, 200, {
        'Content-Type': 'application/pdf',
        'Content-Disposition': f'{inst.name}_Report.pdf'
    }
# ================= LOGOUT =================
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))


if __name__ == "__main__":
    app.run(debug=True)