import os
from flask import Flask, render_template, jsonify, request, send_file
import random
import time
import math
from collections import deque
import io

# Optional AI imports
try:
    import google.generativeai as genai
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False

# Optional PDF imports for report Generation
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

app = Flask(__name__)

# ─── Patient Configuration ───
PATIENT_NAME = "Chaitanya"
PATIENT_ID = "MRN-2024-00847"

# ─── Realistic Glucose Simulation Engine ───────────────────────────────
glucose_history = deque(maxlen=120)
alert_log = deque(maxlen=30)
current_simulation = 'normal'
last_glucose = 110.0  # Start at a realistic baseline
sim_speed = 1.0
virtual_elapsed_seconds = 0.0
last_tick_time = time.time()

def physiological_glucose(mode, elapsed_seconds):
    """
    Generate physiologically realistic glucose values with smooth transitions,
    Gaussian noise, and circadian-like drift. Models MARD ~9%.
    """
    global last_glucose
    noise = random.gauss(0, 3)  
    drift = math.sin(elapsed_seconds / 300) * 5  

    if mode == 'normal':
        target = 115 + drift + noise
        last_glucose += (target - last_glucose) * 0.08 + random.gauss(0, 2)
    elif mode == 'hyper':
        target = 265 + drift + noise
        last_glucose += (target - last_glucose) * 0.06 + random.gauss(0, 3)
    elif mode == 'hypo':
        target = 48 + noise
        last_glucose += (target - last_glucose) * 0.07 + random.gauss(0, 2)
    elif mode == 'meal':
        phase = elapsed_seconds % 120
        if phase < 40:
            target = 190 + (phase / 40) * 60 + noise
        else:
            target = 250 - ((phase - 40) / 80) * 100 + noise
        last_glucose += (target - last_glucose) * 0.1 + random.gauss(0, 2)
    elif mode == 'exercise':
        target = 78 + math.sin(elapsed_seconds / 60) * 12 + noise
        last_glucose += (target - last_glucose) * 0.06 + random.gauss(0, 2)
    elif mode == 'dawn':
        phase = elapsed_seconds % 180
        target = 100 + (phase / 180) * 80 + noise
        last_glucose += (target - last_glucose) * 0.05 + random.gauss(0, 2)
    elif mode == 'dka':
        target = 340 + drift + noise
        last_glucose += (target - last_glucose) * 0.04 + random.gauss(0, 4)
    elif mode == 'insulin':
        phase = elapsed_seconds % 180
        if phase < 30:
            target = 220 + noise
        elif phase < 120:
            target = 220 - ((phase - 30) / 90) * 140 + noise
        else:
            target = 100 + noise
        last_glucose += (target - last_glucose) * 0.09 + random.gauss(0, 2)

    last_glucose = max(30, min(400, last_glucose))
    return round(last_glucose, 1)


@app.route('/')
def index():
    return render_template('index.html', patient_name=PATIENT_NAME, patient_id=PATIENT_ID)


@app.route('/data')
def get_data():
    global virtual_elapsed_seconds, last_tick_time
    
    now = time.time()
    delta = now - last_tick_time
    virtual_elapsed_seconds += delta * sim_speed
    last_tick_time = now

    glucose = physiological_glucose(current_simulation, virtual_elapsed_seconds)
    timestamp = now
    glucose_history.append({'glucose': glucose, 'time': timestamp})

    readings = [r['glucose'] for r in glucose_history]
    n = len(readings)
    tir = round(sum(1 for g in readings if 70 <= g <= 180) / n * 100, 1) if n else 100
    tar = round(sum(1 for g in readings if g > 180) / n * 100, 1) if n else 0
    tar_critical = round(sum(1 for g in readings if g > 250) / n * 100, 1) if n else 0
    tbr = round(sum(1 for g in readings if g < 70) / n * 100, 1) if n else 0
    tbr_critical = round(sum(1 for g in readings if g < 54) / n * 100, 1) if n else 0
    avg_glucose = round(sum(readings) / n, 1) if n else 110
    gmi = round(3.31 + 0.02392 * avg_glucose, 1)

    if n > 1:
        mean_g = sum(readings) / n
        variance = sum((g - mean_g) ** 2 for g in readings) / n
        std_dev = math.sqrt(variance)
        cv = round((std_dev / mean_g) * 100, 1) if mean_g > 0 else 0
    else:
        std_dev, cv = 0, 0

    if glucose > 250:
        status, severity = "CRITICAL HIGH", "critical"
    elif glucose > 180:
        status, severity = "Hyperglycemia", "warning"
    elif glucose < 54:
        status, severity = "CRITICAL LOW", "critical"
    elif glucose < 70:
        status, severity = "Hypoglycemia", "warning"
    else:
        status, severity = "In Range", "normal"

    if severity != "normal":
        if len(alert_log) == 0 or alert_log[0]['status'] != status or alert_log[0]['time'] != time.strftime('%H:%M:%S'):
            alert_log.appendleft({
                'time': time.strftime('%H:%M:%S'),
                'glucose': glucose,
                'status': status,
                'severity': severity
            })

    est_hba1c = round((avg_glucose + 46.7) / 28.7, 1)

    return jsonify({
        "glucose": glucose,
        "timestamp": timestamp,
        "tir": tir,
        "tar": tar,
        "tar_critical": tar_critical,
        "tbr": tbr,
        "tbr_critical": tbr_critical,
        "avg_glucose": avg_glucose,
        "gmi": gmi,
        "est_hba1c": est_hba1c,
        "cv": cv,
        "std_dev": round(std_dev, 1),
        "mard": 9.2,
        "status": status,
        "severity": severity,
        "mode": current_simulation,
        "speed": sim_speed,
        "trend": list(glucose_history)[-60:],
        "alerts": list(alert_log)[:10]
    })


@app.route('/simulate', methods=['POST'])
def simulate():
    global current_simulation, last_glucose, virtual_elapsed_seconds, last_tick_time, sim_speed
    
    new_mode = request.json.get('mode')
    new_speed = request.json.get('speed')
    
    if new_mode and new_mode != current_simulation:
        current_simulation = new_mode
        virtual_elapsed_seconds = 0.0
        glucose_history.clear()
        alert_log.clear()
        start_values = {
            'normal': 110, 'hyper': 160, 'hypo': 90, 'meal': 120,
            'exercise': 110, 'dawn': 95, 'dka': 200, 'insulin': 210
        }
        last_glucose = start_values.get(new_mode, 110)

    if new_speed is not None:
        sim_speed = float(new_speed)
        
    last_tick_time = time.time()
    return jsonify({"status": "ok", "mode": current_simulation, "speed": sim_speed})

# ─── Gemini AI Meal Analysis ───
@app.route('/ai_analysis', methods=['POST'])
def ai_analysis():
    import requests
    
    api_key = "AIzaSyC3MGJCPsFdTN5vzrP8NGQ7-EQQVZRICAc"
    meal_desc = request.json.get('meal')
    
    if not meal_desc:
        return jsonify({"error": "Missing meal description."}), 400

    try:
        prompt = f"""
        You are an expert endocrinologist and diabetes educator analyzing a meal for a Type 1 Diabetic patient named {PATIENT_NAME}.
        The patient reports eating: "{meal_desc}".
        
        Provide a concise, extremely professional clinical summary including:
        1. Estimated total carbohydrates, protein, and fat.
        2. Expected glycemic impact (spike timeline, severity).
        3. A specific recommendation for insulin timing (e.g., pre-bolus time, split bolus suggestion) or other clinical advice.
        
        Keep it under 150 words. Format with clean bullet points. Do not use asterisks or markdown styling.
        """
        
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}]
        }
        
        response = requests.post(url, headers=headers, json=payload)
        data = response.json()
        
        if response.status_code != 200:
            error_msg = data.get('error', {}).get('message', 'Unknown API Error')
            return jsonify({"error": f"API Error: {error_msg}"}), 500
            
        text = data['candidates'][0]['content']['parts'][0]['text'].replace('*', '')
        return jsonify({"analysis": text})
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ─── PDF Report Generation ───
@app.route('/download_report')
def download_report():
    if not PDF_AVAILABLE:
        return "ReportLab is not installed.", 500

    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    
    # Header
    p.setFillColor(colors.HexColor('#0c1221'))
    p.rect(0, height - 80, width, 80, fill=1)
    
    p.setFillColor(colors.white)
    p.setFont("Helvetica-Bold", 24)
    p.drawString(40, height - 45, "CGM Digital Twin Clinical Report")
    
    p.setFont("Helvetica", 12)
    p.drawString(40, height - 65, f"Generated for: {PATIENT_NAME} | ID: {PATIENT_ID} | Date: {time.strftime('%Y-%m-%d')}")
    
    # Current Metrics
    readings = [r['glucose'] for r in glucose_history]
    n = len(readings)
    tir = round(sum(1 for g in readings if 70 <= g <= 180) / n * 100, 1) if n else 100
    tar = round(sum(1 for g in readings if g > 180) / n * 100, 1) if n else 0
    tbr = round(sum(1 for g in readings if g < 70) / n * 100, 1) if n else 0
    avg = round(sum(readings) / n, 1) if n else 110
    gmi = round(3.31 + 0.02392 * avg, 1)

    p.setFillColor(colors.black)
    p.setFont("Helvetica-Bold", 16)
    p.drawString(40, height - 120, "Glycemic Control Summary (Current Session)")
    
    p.setFont("Helvetica", 12)
    p.drawString(40, height - 150, f"Average Glucose: {avg} mg/dL")
    p.drawString(40, height - 170, f"Glucose Management Indicator (GMI): {gmi}% (Est. HbA1c)")
    
    # TIR Breakdown
    p.drawString(40, height - 210, f"Time in Range (70-180 mg/dL): {tir}%")
    p.drawString(40, height - 230, f"Time Above Range (>180 mg/dL): {tar}%")
    p.drawString(40, height - 250, f"Time Below Range (<70 mg/dL): {tbr}%")
    
    # Alerts
    p.setFont("Helvetica-Bold", 16)
    p.drawString(40, height - 300, "Recent Alerts & Warnings")
    p.setFont("Helvetica", 11)
    
    y = height - 330
    if not alert_log:
         p.drawString(40, y, "No alerts recorded in current session. Patient stable.")
    else:
        for idx, alert in enumerate(list(alert_log)[:8]):
            p.drawString(40, y, f"[{alert['time']}] {alert['status']} — {alert['glucose']} mg/dL")
            y -= 20
            
    # Footer
    p.setFont("Helvetica-Oblique", 10)
    p.setFillColor(colors.gray)
    p.drawString(40, 40, "Confidential Medical Data. Generated by CGM Digital Twin System.")
    
    p.showPage()
    p.save()
    
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"CGM_Report_{PATIENT_NAME}_{time.strftime('%Y%m%d')}.pdf",
        mimetype='application/pdf'
    )


if __name__ == '__main__':
    app.run(debug=True)
