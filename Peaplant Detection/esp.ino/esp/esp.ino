#include "DHT.h"

// --- PINS ---
#define DHTPIN 4       // Temp/Hum Sensor
#define DHTTYPE DHT11
#define SOIL_PIN_1 32  
#define RELAY_PIN 26    // Pump Relay

// --- CALIBRATION ---
const int AirValue = 3500;   
const int WaterValue = 1500; 

// --- VARIABLES ---
DHT dht(DHTPIN, DHTTYPE);
String command = "";

// --- TIMERS ---
unsigned long previousMillisDHT = 0;
const long intervalDHT = 3000; // 3 seconds

float currentH = 0.0;
float currentT = 0.0;

void setup() {
  Serial.begin(115200); 
  
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, HIGH); 

  dht.begin();
  
  // Read DHT once at startup
  currentH = dht.readHumidity();
  currentT = dht.readTemperature();
  if (isnan(currentH) || isnan(currentT)) {
    currentH = 0.0;
    currentT = 0.0;
  }
}

void loop() {
  // 1. UPDATE DHT EVERY 3 SECONDS
  unsigned long currentMillis = millis();
  if (currentMillis - previousMillisDHT >= intervalDHT) {
    previousMillisDHT = currentMillis;
    
    float tempH = dht.readHumidity();
    float tempT = dht.readTemperature();
    
    // Only update variables if reading was successful
    if (!isnan(tempH) && !isnan(tempT)) {
      currentH = tempH;
      currentT = tempT;
    }
  }

  // 2. READ SOIL SENSORS CONTINUOUSLY
  int rawSoil_1 = analogRead(SOIL_PIN_1);
  
  int soilPercent1 = map(rawSoil_1, AirValue, WaterValue, 0, 100);
  soilPercent1 = constrain(soilPercent1, 0, 100);
  
  // 3. SEND DATA TO SERIAL (Format: Temp,Hum,Soil)
  Serial.print(currentT);
  Serial.print(",");
  Serial.print(currentH);
  Serial.print(",");
  Serial.println(soilPercent1);

  // 4. LISTEN FOR COMMANDS
  if (Serial.available() > 0) {
    command = Serial.readStringUntil('\n'); 
    command.trim(); 

    if (command == "PUMP_ON") {
      digitalWrite(RELAY_PIN, LOW);
    } 
    else if (command == "PUMP_OFF") {
      digitalWrite(RELAY_PIN, HIGH);
    }
  }

  delay(100); // Tiny delay to prevent Serial from flooding and crashing Python
}