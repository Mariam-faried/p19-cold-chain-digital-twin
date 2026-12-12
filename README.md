# Project 19: Cold Chain Refrigerator Digital Twin

A simulated digital twin of a refrigerator / cold box. It mirrors the thermal state of the fridge, warns when the cold chain is at risk, predicts how long until the temperature becomes unsafe after a door opening, and estimates compressor duty cycle and energy.

Everything runs as a **simulation**: no physical hardware is needed.

Team: *(add team member names here)*

Wokwi project (ESP32 + sensors): https://wokwi.com/projects/483233986227501057


## How it works

```
 Wokwi (simulated ESP32 + sensors)
        |  publishes JSON every ~1 s
        v
   MQTT broker (broker.hivemq.com)
        |                         ^
        v                         |
 Python twin (twin_receiver.py)   |  publishes prediction
   Newton's law of cooling,       |
   duty cycle, energy  -----------+
        |
        v
 Web dashboard (dashboard.html) subscribes to both topics
```

| Layer | What it does | Where |
|---|---|---|
| Physical layer (simulated) | DS18B20 temperature, DHT22 humidity, door switch, current sensor, buzzer, relay (backup fan) | `firmware/diagram.json` |
| Edge layer | ESP32 reads sensors, runs local safety logic (fan and alarm), sends data over Wi-Fi + MQTT | `firmware/sketch.ino` |
| Twin model | Predicts time-to-unsafe temperature, computes duty cycle and energy | `twin/twin_receiver.py` |
| Application layer | Live dashboard with status, alarms and temperature chart | `dashboard/dashboard.html` |

## Simulated parts and substitutions

| Project brief | Used in the simulation |
|---|---|
| ESP32 or ESP8266 | ESP32 (Wokwi) |
| DS18B20 probes | DS18B20 |
| DHT22 | DHT22 |
| Magnetic reed door switch | Slide switch (HIGH = door open) |
| ACS712 current sensor | Potentiometer mapped to 0-5 A (ACS712 is not available in Wokwi) |
| Buzzer, relay for backup fan | Buzzer, relay module |
| Wi-Fi/GSM (SIM800L), MQTT | Wi-Fi + MQTT. GSM cannot be simulated, so SMS alerts are replaced by the dashboard alarm and the buzzer |
| Blynk IoT or ThingsBoard | Custom web dashboard using MQTT over WebSockets |
| Newton's law of cooling model | Python (`twin_receiver.py`) |

## Key rules and assumptions

- Fan turns on above **6 C**. Local alarm above **8 C** (unsafe limit) or when the door stays open more than **10 s**.
- Twin model: `T(t) = T_amb + (T0 - T_amb) * exp(-k*t)` with `T_amb = 25 C`, `k = 0.002 1/s` (door open). Time to unsafe: `t = -(1/k) * ln((8 - T_amb) / (T0 - T_amb))`.
- Compressor is considered running when current is above **1 A**. Energy = 220 V x current x time (power factor assumed 1).
- Readings of `-127` (sensor error) are ignored by the twin and the dashboard.

## How to run

1. Open the Wokwi project link above (or create a new ESP32 project and copy the files from `firmware/`). Add the libraries listed in `firmware/libraries.txt`. Press Start.
2. Install the Python library once: `py -m pip install paho-mqtt`
3. Run the twin: `py twin/twin_receiver.py`
4. Open `dashboard/dashboard.html` in Chrome.
5. In Wokwi, click the DS18B20 to change the temperature, move the slide switch to open or close the door, and turn the potentiometer to change the current.

Keep the Wokwi tab visible while running (browsers slow down background tabs).

**Important:** the MQTT broker is public and shared. If more than one person runs the project at the same time with the same topic names, their data will mix. Change the topic prefix (`mariam-p19-cold-chain-digital-twin`) in all three places (`sketch.ino`, `twin_receiver.py`, `dashboard.html`) to something unique.

## MQTT topics

- `<prefix>/telemetry` from ESP32: `{"t":..,"temp":..,"hum":..,"door":0|1,"current":..,"fan":0|1,"alarm":0|1}`
- `<prefix>/twin` from Python: `{"t":..,"temp":..,"status":"OK|WARMING|UNSAFE","eta_s":..,"duty_pct":..,"energy_wh":..}`

## Files

```
firmware/sketch.ino          ESP32 code (sensors, safety logic, Wi-Fi, MQTT)
firmware/diagram.json        Wokwi circuit
firmware/libraries.txt       Arduino libraries used
twin/twin_receiver.py        Digital twin engine (Python)
dashboard/dashboard.html     Live dashboard
```
