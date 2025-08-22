document.getElementById('diabetesForm').onsubmit = async function(e) {
    e.preventDefault();
    const formData = Object.fromEntries(new FormData(e.target));
    const response = await fetch('http://127.0.0.1:5000/predict', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(formData)
    });
    const result = await response.json();
    document.getElementById('result').innerHTML = `
        <p><strong>Predicted Glucose Level:</strong> ${result.PredictedGlucose}</p>
        <p><strong>Diabetic Status:</strong> ${result.DiabeticStatus}</p>
        <p><strong>Health Scheme:</strong> ${result.HealthScheme}</p>
    `;
};

async function loadPatients() {
    const response = await fetch('http://127.0.0.1:5000/patients');
    const patients = await response.json();
    if (patients.length === 0) {
        document.getElementById('records').innerHTML = '<p>No records found.</p>';
        return;
    }
    let table = '<table><tr>';
    for (let key in patients[0]) {
        table += `<th>${key}</th>`;
    }
    table += '</tr>';
    for (let patient of patients) {
        table += '<tr>';
        for (let key in patient) {
            table += `<td>${patient[key]}</td>`;
        }
        table += '</tr>';
    }
    table += '</table>';
    document.getElementById('records').innerHTML = table;
}
