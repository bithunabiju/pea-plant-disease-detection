# 🌱 Pea Plant Doctor (IoT & AI)

An AI-powered diagnostic tool for pea plants that runs on a local Flask server. It integrates real-time hardware sensors (ESP32), on-device TensorFlow analysis, and cloud-based AI fallback (Groq/Gemini) for high-accuracy disease detection.

## 🚀 Features
* **Real-time Hardware Data:** Monitors Temperature, Humidity, and Soil Moisture via ESP32.
* **Smart Automation:** Control water pumps manually or via voice commands.
* **Dual-Layer AI Analysis:** * **Layer 1:** Fast, local TensorFlow model (Offline capable).
    * **Layer 2:** Cloud fallback (Groq/Gemini) for deep analysis when confidence is low.
* **Voice Control:** "Pump On", "Capture", "Check Status" (Optimized for Mobile).
* **Mobile-First Design:** Fully responsive UI with camera integration.

## 🛠️ Hardware Requirements
* **Microcontroller:** ESP32 (connected via USB Serial).
* **Sensors:** DHT11/22 (Temp/Humid), Capacitive Soil Moisture Sensor.
* **Actuators:** 5V Relay Module + Water Pump.
* **PC/Server:** Windows/Linux machine to run the Python backend.

## 📦 Installation

1.  **Clone the repository** (or download files).
2.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
3.  **Setup Environment Variables:**
    Create a `.env` file in the root directory and add your keys:
    ```ini
    GROQ_API_KEY=your_groq_key_here
    GEMINI_API_KEY=your_gemini_key_here
    ```
4.  **Check Serial Port:**
    Open `app.py` and ensure `SERIAL_PORT` matches your ESP32 (e.g., `COM10` on Windows or `/dev/ttyUSB0` on Linux).

## 🏃‍♂️ How to Run

1.  Connect your ESP32 to the PC.
2.  Start the Flask Server:
    ```bash
    python app.py
    ```
3.  **Access on Mobile:**
    * The terminal will show a Network URL (e.g., `https://192.168.1.X:5000`).
    * Open this URL on your phone's browser (Chrome/Safari).
    * *Note: Accept the "Unsafe Connection" warning (required for local HTTPS).*

## 🗣️ Voice Commands
* **"Capture"** → Takes a photo.
* **"Check" / "Analyze"** → Diagnoses the plant health.
* **"Pump On"** → Turns on the water pump.
* **"Pump Off"** → Turns off the water pump.

## ⌨️ Keyboard Shortcuts (Laptop Demo)
* **Spacebar** → Capture Photo
* **C** → Check/Analyze
* **P** → Toggle Pump
* **R** → Retake Photo