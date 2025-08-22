let lastPrediction = null;
const diabetesForm = document.getElementById('diabetesForm');
if (diabetesForm) {
    diabetesForm.onsubmit = async function(e) {
        e.preventDefault();
        if (!window.isLoggedIn) {
            const lr = document.getElementById('loginResult');
            if (lr) lr.innerHTML = '<span style="color:#b7791f">Please login to use prediction.</span>';
            return;
        }
        const formData = Object.fromEntries(new FormData(e.target));
        try {
            const response = await fetch('/predict', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(formData)
            });
            if (!response.ok) {
                throw new Error('Network response was not ok: ' + response.status);
            }
                        const result = await response.json();
                        const glucose = Number(result.PredictedGlucose);
                        const glucoseStr = isFinite(glucose) ? glucose.toFixed(1) : result.PredictedGlucose;
                        const status = String(result.DiabeticStatus || '').toLowerCase();
                        const scheme = result.HealthScheme || '-';
                        const statusClass = status.includes('hyper') ? 'status-hyper' : (status.includes('hypo') ? 'status-hypo' : 'status-normal');

                        // Doctor's note text per status, concise and responsible
                        let note = '';
                        if (status.includes('hyper')) {
                                note = 'Your glucose estimate is higher than the usual range. This result does not confirm diabetes, but it suggests you should consult a clinician for evaluation and tests (for example, fasting glucose and HbA1c). In the meantime, stay hydrated and be mindful of carbohydrate intake. Seek urgent care if you feel very unwell.';
                        } else if (status.includes('hypo')) {
                                note = 'Your glucose estimate is below the usual range. If you feel shaky, sweaty, dizzy, or confused, consider checking your blood sugar and having quick‑acting carbohydrates. Please discuss recurring episodes with a healthcare professional.';
                        } else {
                                note = 'Your glucose estimate is within the expected range. Keep a balanced diet, regular physical activity, and routine health checks. If you have symptoms, risk factors, or concerns, consider speaking with a healthcare professional.';
                        }

                        // Save latest prediction for PDF report
                        lastPrediction = {
                            patientName: formData.PatientName,
                            patientId: formData.PatientID,
                            predictedGlucose: glucoseStr,
                            diabeticStatus: result.DiabeticStatus,
                            healthScheme: scheme,
                            note,
                            timestamp: new Date().toISOString()
                        };

                        document.getElementById('result').innerHTML = `
                            <div class="result-card ${statusClass}">
                                <div class="result-main">
                                    <p><strong>Predicted Glucose Level:</strong> ${glucoseStr}</p>
                                    <p><strong>Diabetic Status:</strong> ${result.DiabeticStatus}</p>
                                    <p><strong>Suggested Health Scheme:</strong> ${scheme}</p>
                                </div>
                                <div class="doctor-note" role="note" aria-label="Doctor's note">
                                    <h4>Doctor’s note</h4>
                                    <p>${note}</p>
                                    <p class="disclaimer">This is an AI‑assisted estimate and not a medical diagnosis.</p>
                                </div>
                                <div style="margin-top:12px;">
                                    <button type="button" onclick="downloadPredictionPDF()">Download Report (PDF)</button>
                                </div>
                            </div>`;
        } catch (error) {
            document.getElementById('result').innerHTML = `<p style='color:red;'>Error: ${error.message}</p>`;
            console.error('Predict error:', error);
        }
    };
}

async function loadPatients() {
    if (!window.isLoggedIn) {
        const lr = document.getElementById('loginResult');
        if (lr) lr.innerHTML = '<span style="color:#b7791f">Please login to view records.</span>';
        return;
    }
    const response = await fetch('/patients');
    const patients = await response.json();
    if (patients.length === 0) {
        document.getElementById('records').innerHTML = '<p>No records found.</p>';
        return;
    }
    // Always show these columns first
    const requiredColumns = ["Patient Name", "Patient ID"];
    // Get all unique keys from all patients
    let allKeys = new Set(requiredColumns);
    for (let patient of patients) {
        Object.keys(patient).forEach(k => allKeys.add(k));
    }
    let columns = Array.from(allKeys);
    let table = '<div class="table-container"><table><tr>';
    for (let key of columns) {
        table += `<th>${key}</th>`;
    }
    table += '</tr>';
    for (let patient of patients) {
        table += '<tr>';
        for (let key of columns) {
            table += `<td>${patient[key] !== undefined ? patient[key] : ''}</td>`;
        }
        table += '</tr>';
    }
    table += '</table></div>';
    document.getElementById('records').innerHTML = table;
}

function downloadRecords(kind) {
    if (!window.isLoggedIn) {
        const lr = document.getElementById('loginResult');
        if (lr) lr.innerHTML = '<span style="color:#b7791f">Please login to download records.</span>';
        return;
    }
    let url = '';
    if (kind === 'excel') url = '/download_excel';
    else if (kind === 'csv') url = '/download_csv';
    else if (kind === 'json') url = '/download_json';
    else if (kind === 'pdf') url = '/download_pdf';
    if (!url) return;
    // Create a temporary link to trigger download
    const a = document.createElement('a');
    a.href = url;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    setTimeout(() => a.remove(), 0);
}

async function downloadPredictionPDF() {
    if (!window.isLoggedIn) {
        const lr = document.getElementById('loginResult');
        if (lr) lr.innerHTML = '<span style="color:#b7791f">Please login to download the report.</span>';
        return;
    }
    if (!lastPrediction) {
        const res = document.getElementById('result');
        if (res) res.insertAdjacentHTML('beforeend', '<p style="color:#b7791f">Please run a prediction first.</p>');
        return;
    }
    try {
        const response = await fetch('/download_prediction_pdf', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(lastPrediction)
        });
        if (!response.ok) throw new Error('Failed to generate PDF');
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        const pid = (lastPrediction.patientId || 'SmartHealth').toString().replace(/[^\w\-]+/g, '_');
        a.href = url; a.download = `Prediction_Report_${pid}.pdf`;
        document.body.appendChild(a); a.click(); a.remove();
        URL.revokeObjectURL(url);
    } catch (err) {
        console.error('PDF download error:', err);
        const res = document.getElementById('result');
        if (res) res.insertAdjacentHTML('beforeend', `<p style="color:red">${err.message}</p>`);
    }
}
