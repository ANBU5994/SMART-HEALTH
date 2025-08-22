import json
import os
from flask import Flask, request, jsonify
import pandas as pd
import joblib
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
STATIC_DIR = BASE_DIR / 'static'

# Portable, repository-relative paths (work on Render and local)
USERS_FILE = str(BASE_DIR / 'users.json')

def load_users():
    if not os.path.exists(USERS_FILE):
        return []
    with open(USERS_FILE, "r") as f:
        return json.load(f)

def save_users(users):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f)

app = Flask(__name__)

@app.route('/register', methods=['POST'])
def register():
    data = request.json
    users = load_users()
    if any(u['username'] == data['username'] for u in users):
        return jsonify({'success': False, 'message': 'Username already exists.'}), 400
    if data.get('passKey') != '11902':
        return jsonify({'success': False, 'message': 'Invalid pass key.'}), 400
    users.append({'username': data['username'], 'password': data['password']})
    save_users(users)
    return jsonify({'success': True, 'message': 'Registration successful!'}), 200

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    users = load_users()
    user = next((u for u in users if u['username'] == data['username'] and u['password'] == data['password']), None)
    if user:
        return jsonify({'success': True, 'message': 'Login successful!'}), 200
    else:
        return jsonify({'success': False, 'message': 'Invalid username or password.'}), 401

# Load model and scaler
model = joblib.load(str((PROJECT_ROOT / 'random_forest_model.pkl').resolve()))
scaler = joblib.load(str((PROJECT_ROOT / 'scaler.pkl').resolve()))
excel_path = str((BASE_DIR / 'PATIENT_DETAILS.xlsx').resolve())

print("Excel path set to:", excel_path)
# Ensure Excel file has correct columns if it does not exist
REQUIRED_COLUMNS = [
    "Patient Name", "Patient ID", "Pregnancies", "Glucose", "Blood Pressure",
    "Skin Thickness", "Insulin", "BMI", "Diabetes Pedigree Function", "Age",
    "Predicted Glucose Level", "Diabetic Status", "Health Scheme"
]
def ensure_excel_file():
    if not os.path.exists(excel_path):
        pd.DataFrame(columns=REQUIRED_COLUMNS).to_excel(excel_path, index=False)
ensure_excel_file()

# ---------- PDF helpers ----------
BRAND_PRIMARY = colors.HexColor('#2193b0')
BRAND_LIGHT = colors.HexColor('#e8f6fb')

def pdf_header_elements(title_text: str, subtitle_text: str = None, logo_path: str = None):
    """Return a list of flowables rendering a simple branded header.
    If logo_path is provided and exists, it will be shown on the left.
    """
    styles = getSampleStyleSheet()
    parts = []
    # Optional logo
    if logo_path and os.path.exists(logo_path):
        try:
            img = Image(logo_path, width=48, height=48)
            parts.append(img)
        except Exception:
            pass
    # Title
    title = Paragraph(f"<para spaceb='3'><b>{title_text}</b></para>", styles['Heading2'])
    parts.append(title)
    if subtitle_text:
        subtitle = Paragraph(subtitle_text, styles['Normal'])
        parts.append(subtitle)
    # A thin brand bar
    parts.append(Spacer(1, 6))
    # Using a single-cell table as a line with brand color
    line = Table([[" "]], colWidths=[520], rowHeights=[2])
    line.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,-1), BRAND_PRIMARY), ('INNERGRID', (0,0), (-1,-1), 0, BRAND_PRIMARY), ('BOX', (0,0), (-1,-1), 0, BRAND_PRIMARY)]))
    parts += [line, Spacer(1, 8)]
    return parts

@app.route('/predict', methods=['POST'])
def predict():
    try:
        data = request.json
        print('Received data:', data)
        input_data = [
            data['Pregnancies'], data['Glucose'], data['BloodPressure'],
            data['SkinThickness'], data['Insulin'], data['BMI'],
            data['DiabetesPedigreeFunction'], data['Age']
        ]
        print('Input data:', input_data)
        std_data = scaler.transform([input_data])
        predicted_glucose = model.predict(std_data)[0]
        if predicted_glucose < 70:
            diabetic_status = 'Hypoglycemic'
            health_scheme = 'PMBJP'
        elif 70 <= predicted_glucose <= 110:
            diabetic_status = 'Normal'
            health_scheme = 'Regular check-ups'
        else:
            diabetic_status = 'Hyperglycemic'
            health_scheme = 'PMJAY'
        ensure_excel_file()
        record = {col: data.get(col.replace(' ', ''), '') for col in REQUIRED_COLUMNS}
        record["Predicted Glucose Level"] = predicted_glucose
        record["Diabetic Status"] = diabetic_status
        record["Health Scheme"] = health_scheme
        df = pd.DataFrame([record])
        existing = pd.read_excel(excel_path)
        df = pd.concat([existing, df], ignore_index=True)
        df.to_excel(excel_path, index=False)
        return jsonify({
            "PredictedGlucose": predicted_glucose,
            "DiabeticStatus": diabetic_status,
            "HealthScheme": health_scheme
        })
    except Exception as e:
        print('Error in /predict:', e)
        return jsonify({'error': str(e)}), 500

@app.route('/patients', methods=['GET'])
def patients():
    ensure_excel_file()
    df = pd.read_excel(excel_path)
    # Always return all required columns, filling missing ones with empty string
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ''
    return df[REQUIRED_COLUMNS].to_json(orient='records')




# Serve index.html as homepage
from flask import send_from_directory, send_file

@app.route('/')
def home():
    return send_from_directory(str(STATIC_DIR), 'index.html')

@app.route('/healthz')
def healthz():
    return jsonify({"status": "ok"})

# Endpoint to download the Excel file
@app.route('/download_excel', methods=['GET'])
def download_excel():
    ensure_excel_file()
    # Provide a friendly filename
    return send_file(excel_path, as_attachment=True, download_name='PATIENT_DETAILS.xlsx')

@app.route('/download_csv', methods=['GET'])
def download_csv():
    """Download patient records as CSV with consistent column ordering."""
    ensure_excel_file()
    df = pd.read_excel(excel_path)
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ''
    # Ensure column order
    csv_data = df[REQUIRED_COLUMNS].to_csv(index=False)
    return send_file(BytesIO(csv_data.encode('utf-8-sig')),
                     mimetype='text/csv',
                     as_attachment=True,
                     download_name='PATIENT_DETAILS.csv')

@app.route('/download_json', methods=['GET'])
def download_json():
    """Download patient records as JSON file with UTF-8 BOM for compatibility."""
    ensure_excel_file()
    df = pd.read_excel(excel_path)
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ''
    data = df[REQUIRED_COLUMNS].to_json(orient='records')
    return send_file(BytesIO(data.encode('utf-8-sig')),
                     mimetype='application/json',
                     as_attachment=True,
                     download_name='PATIENT_DETAILS.json')

@app.route('/download_pdf', methods=['GET'])
def download_pdf():
    """Generate a simple PDF (A4 landscape) of patient records with consistent columns."""
    ensure_excel_file()
    df = pd.read_excel(excel_path)
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ''
    df = df[REQUIRED_COLUMNS]

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    elements = []
    elements += pdf_header_elements("Smart Health — Patient Records")

    # Prepare table data
    data = [list(df.columns)] + df.fillna("").astype(str).values.tolist()

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2193b0')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.HexColor('#e8f6fb')]),
        ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#a7d9e8')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))

    elements.append(table)
    doc.build(elements)
    pdf = buffer.getvalue()
    buffer.close()
    return send_file(BytesIO(pdf), mimetype='application/pdf', as_attachment=True, download_name='PATIENT_DETAILS.pdf')

@app.route('/download_prediction_pdf', methods=['POST'])
def download_prediction_pdf():
    """Generate a one-page PDF report for a single prediction, including the doctor's note."""
    data = request.get_json(force=True) or {}
    patient_name = data.get('patientName') or data.get('PatientName') or '-'
    patient_id = data.get('patientId') or data.get('PatientID') or '-'
    glucose = data.get('predictedGlucose') or data.get('PredictedGlucose') or '-'
    status = data.get('diabeticStatus') or data.get('DiabeticStatus') or '-'
    scheme = data.get('healthScheme') or data.get('HealthScheme') or '-'
    note = data.get('note') or ''
    ts = data.get('timestamp')
    try:
        ts_dt = datetime.fromisoformat(ts.replace('Z','')) if isinstance(ts, str) else datetime.now()
    except Exception:
        ts_dt = datetime.now()

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    elements = []
    elements += pdf_header_elements("Smart Health — Diabetes Prediction Report", subtitle_text=f"Generated on: {ts_dt.strftime('%Y-%m-%d %H:%M')}")

    # Summary table
    summary_data = [
        ["Patient Name", str(patient_name)],
        ["Patient ID", str(patient_id)],
        ["Predicted Glucose", str(glucose)],
        ["Diabetic Status", str(status)],
        ["Suggested Health Scheme", str(scheme)],
    ]
    t = Table(summary_data, hAlign='LEFT', colWidths=[160, 360])
    t.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.4, colors.HexColor('#a7d9e8')),
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#e8f6fb')),
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f7fcff')]),
    ]))
    elements += [t, Spacer(1, 12)]

    # Doctor note
    dn_title = Paragraph("Doctor’s note", styles['Heading4'])
    dn_body = Paragraph(str(note), styles['Normal'])
    disclaimer = Paragraph("This is an AI‑assisted estimate and not a medical diagnosis.", styles['Italic'])
    elements += [dn_title, dn_body, Spacer(1, 6), disclaimer]

    doc.build(elements)
    pdf_bytes = buf.getvalue(); buf.close()
    filename = f"Prediction_Report_{patient_id or 'SmartHealth'}.pdf"
    return send_file(BytesIO(pdf_bytes), mimetype='application/pdf', as_attachment=True, download_name=filename)

if __name__ == '__main__':
    app.run(debug=True)
