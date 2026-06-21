import os
import json
import io
import socket
import time
import base64
import threading
import serial
import numpy as np 
from datetime import datetime
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from PIL import Image

import tensorflow as tf
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image as keras_image
from groq import Groq

load_dotenv()

app = Flask(__name__)

# --- ⚙️ HARDWARE CONFIGURATION ---
SERIAL_PORT = 'COM3' # Update to your actual Kubuntu port if needed (e.g., /dev/ttyUSB0)
BAUD_RATE = 115200

# Global Hardware & App State
HARDWARE_DATA = {
    "temperature": 0.0,
    "humidity": 0.0,
    "soil_moisture": 0.0,
    "pump_status": False,
    "pump_mode": "manual", # 'manual' or 'auto'
    "moisture_threshold": 30.0
}

DETECTION_HISTORY = [] # Stores recent AI scans
serial_lock = threading.Lock()
ser = None

# --- 🔌 SERIAL CONNECTION SETUP ---
def init_serial():
    global ser
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
        print(f"✅ Connected to ESP32 on {SERIAL_PORT}")
    except Exception as e:
        print(f"❌ Could not connect to {SERIAL_PORT}: {e}")
        ser = None

# --- 🧵 BACKGROUND THREAD: SENSORS & AUTO PUMP ---
def read_serial_loop():
    global ser, HARDWARE_DATA
    while True:
        if ser is None:
            time.sleep(2)
            continue

        try:
            with serial_lock:
                # 1. Read Data
                if ser.in_waiting > 0:
                    line = ser.readline().decode('utf-8').strip()
                    if "clk" not in line and "drv" not in line and line:
                        data = line.split(',')
                        if len(data) == 3:
                            HARDWARE_DATA["temperature"] = float(data[0])
                            HARDWARE_DATA["humidity"] = float(data[1])
                            HARDWARE_DATA["soil_moisture"] = float(data[2])

                # 2. Auto-Pump Logic (The Autopilot)
                if HARDWARE_DATA["pump_mode"] == "auto":
                    moisture = HARDWARE_DATA["soil_moisture"]
                    threshold = HARDWARE_DATA["moisture_threshold"]
                    current_pump_state = HARDWARE_DATA["pump_status"]

                    # If too dry, turn on. If wet enough, turn off.
                    if moisture < threshold and not current_pump_state:
                        HARDWARE_DATA["pump_status"] = True
                        if ser.is_open: ser.write(b"PUMP_ON\n")
                        print("💧 Auto-Mode: Pump turned ON")
                    elif moisture >= threshold and current_pump_state:
                        HARDWARE_DATA["pump_status"] = False
                        if ser.is_open: ser.write(b"PUMP_OFF\n")
                        print("🛑 Auto-Mode: Pump turned OFF")
                
        except ValueError:
            pass
        except Exception as e:
            print(f"⚠️ Serial Error: {e}")
            time.sleep(1)

init_serial()
thread = threading.Thread(target=read_serial_loop)
thread.daemon = True 
thread.start()

# --- AI CONFIGURATION ---
groq_api_key = os.getenv("GROQ_API_KEY")
if not groq_api_key:
    raise ValueError("❌ Missing GROQ_API_KEY in .env.")
client_groq = Groq(api_key=groq_api_key)

print("⏳ Loading local AI model...")
try:
    LOCAL_MODEL = load_model('PeaDetect.h5', compile=False)
    print("✅ Local AI model loaded successfully!")
except Exception as e:
    print(f"❌ Failed to load local model: {e}")
    LOCAL_MODEL = None

CLASS_NAMES = ['DOWNY_MILDEW_LEAF', 'FRESH_LEAF', 'LEAFMINNER_LEAF', 'POWDER_MILDEW_LEAF']
CONFIDENCE_THRESHOLD = 99.0 

# --- API ROUTES ---
@app.route('/api/state', methods=['GET'])
def get_state():
    return jsonify({
        "hardware": HARDWARE_DATA,
        "history": DETECTION_HISTORY
    })

@app.route('/api/control', methods=['POST'])
def control_system():
    global ser, HARDWARE_DATA
    data = request.json
    
    # Update Mode & Threshold
    if 'mode' in data:
        HARDWARE_DATA['pump_mode'] = data['mode']
    if 'threshold' in data:
        HARDWARE_DATA['moisture_threshold'] = float(data['threshold'])
        
    # Manual Pump Control
    if 'action' in data and HARDWARE_DATA['pump_mode'] == 'manual':
        new_status = data['action'] == 'on'
        if data['action'] == 'toggle':
            new_status = not HARDWARE_DATA['pump_status']
            
        HARDWARE_DATA["pump_status"] = new_status
        if ser and ser.is_open:
            cmd = b"PUMP_ON\n" if new_status else b"PUMP_OFF\n"
            try:
                with serial_lock: ser.write(cmd)
            except Exception as e:
                print(f"❌ Command failed: {e}")

    return jsonify({"status": "success", "state": HARDWARE_DATA})

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def log_history(disease, confidence, source):
    global DETECTION_HISTORY
    entry = {
        "time": datetime.now().strftime("%I:%M %p"),
        "disease": disease,
        "confidence": confidence,
        "source": source
    }
    DETECTION_HISTORY.insert(0, entry)
    if len(DETECTION_HISTORY) > 20: # Keep it tight, top 20 only
        DETECTION_HISTORY.pop()

def get_local_predictions(pil_image):
    if LOCAL_MODEL is None: return None, 0.0
    if pil_image.mode in ('RGBA', 'LA') or (pil_image.mode == 'P' and 'transparency' in pil_image.info):
        alpha = pil_image.convert('RGBA').split()[-1]
        bg = Image.new("RGB", pil_image.size, (255, 255, 255))
        bg.paste(pil_image, mask=alpha)
        pil_image = bg
    else:
        pil_image = pil_image.convert('RGB')

    try:
        pil_image = pil_image.resize((224, 224))
        img_array = keras_image.img_to_array(pil_image)
        img_array = np.expand_dims(img_array, axis=0) 
        score = LOCAL_MODEL.predict(img_array, verbose=0)[0]
        return CLASS_NAMES[np.argmax(score)], float(np.max(score))
    except Exception:
        return None, 0.0

def verify_image_groq(image):
    try:
        if image.mode != 'RGB': image = image.convert('RGB')
        buffered = io.BytesIO()
        image.save(buffered, format="JPEG")
        img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
        
        chat_completion = client_groq.chat.completions.create(
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": "Is this a plant or a leaf? Answer exactly 'YES' if it is. If NOT, answer with the NAME of the object. Output ONLY one word."},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_str}"}}
                ],
            }],
            model="meta-llama/llama-4-scout-17b-16e-instruct", 
        )
        text = chat_completion.choices[0].message.content.strip().upper().replace('.', '').replace("'", "")
        return (True, "Pea Plant") if any(w in text for w in ["YES", "PLANT", "LEAF"]) else (False, text.title())
    except Exception:
        return True, "Unknown"

def get_groq_analysis(image):
    try:
        if image.mode != 'RGB': image = image.convert('RGB')
        image.thumbnail((1024, 1024))
        buffered = io.BytesIO()
        image.save(buffered, format='JPEG', quality=85)
        img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
        
        prompt_text = """Analyze this crop image. 
        Return JSON exactly in this format: 
        {"status": "string", "disease_name": "string", "remedies": ["str", "str"], "description": "string"}"""

        chat_completion = client_groq.chat.completions.create(
            messages=[{
                "role": "user",
                "content": [{"type": "text", "text": prompt_text}, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_str}"}}],
            }],
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            response_format={"type": "json_object"}
        )
        return json.loads(chat_completion.choices[0].message.content)
    except Exception as e:
        return {"error": "Groq analysis failed."}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    if 'file' not in request.files: return jsonify({'error': 'No file'})
    file = request.files['file']
    if file.filename == '': return jsonify({'error': 'No file'})
    fallback_enabled = request.form.get('fallback') == 'true'

    try:
        image_pil = Image.open(file.stream)
        detected_class, confidence = get_local_predictions(image_pil)
        if detected_class is None: confidence, detected_class = 0.0, "Unknown"
        conf_percent = float(round(confidence * 100, 2))

        if fallback_enabled:
            is_valid_plant, object_name = verify_image_groq(image_pil)
            if not is_valid_plant:
                return jsonify({"status": "Invalid", "disease_name": "Non-Plant Object", "confidence": 0, "description": f"AI saw a {object_name}.", "remedies": []})

        if confidence > CONFIDENCE_THRESHOLD:
            is_healthy = detected_class == 'FRESH_LEAF'
            disease_name = "None" if is_healthy else detected_class.replace('_', ' ').title()
            log_history(disease_name, conf_percent, "Local AI")
            return jsonify({
                "status": "Healthy" if is_healthy else "Diseased",
                "disease_name": disease_name,
                "confidence": conf_percent,
                "description": "Detected by On-Device AI.",
                "remedies": [] if is_healthy else ["Isolate plant", "Apply fungicide", "Check spacing"]
            })

        elif fallback_enabled:
            groq_data = get_groq_analysis(image_pil)
            if "error" not in groq_data:
                log_history(groq_data.get("disease_name", "Unknown"), 95.0, "Groq Cloud")
            return jsonify(groq_data)
        
        return jsonify({"status": "Unsure", "disease_name": "Low Confidence", "confidence": conf_percent, "description": "Local AI unsure. Enable fallback.", "remedies": []})

    except Exception as e:
        return jsonify({'error': str(e)})

if __name__ == '__main__':
    port = 5000
    ip = get_local_ip()
    print(f"\n🔒 STARTING SERVER")
    print(f"👉 Network: https://{ip}:{port}\n")
    app.run(host='0.0.0.0', port=5000, debug=True, ssl_context='adhoc', use_reloader=False)