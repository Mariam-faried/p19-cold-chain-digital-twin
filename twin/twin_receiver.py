import json
import math
import paho.mqtt.client as mqtt

BROKER = "broker.hivemq.com"
PORT = 1883
BASE = "mariam-p19-cold-chain-digital-twin"
TOPIC_IN = BASE + "/telemetry"
TOPIC_OUT = BASE + "/twin"

T_AMB = 25.0         # ambient temperature (assumed constant), C
T_UNSAFE = 8.0       # unsafe temperature limit, C
K_OPEN = 0.002       # cooling-law constant with door open, 1/s
MAINS_V = 220.0      # assumed supply voltage, V
COMP_ON_AMPS = 1.0   # current above this = compressor running

state = {"last_t": None, "on_s": 0.0, "total_s": 0.0, "energy_ws": 0.0}

def time_to_unsafe(t_now, k):
    if t_now >= T_UNSAFE:
        return 0.0
    return -math.log((T_UNSAFE - T_AMB) / (t_now - T_AMB)) / k

def update_energy(t, amps):
    last = state["last_t"]
    if last is not None and t < last:        # ESP32 restarted
        state.update(on_s=0.0, total_s=0.0, energy_ws=0.0)
        last = None
    if last is not None:
        dt = t - last
        if 0 < dt < 30:
            state["total_s"] += dt
            if amps > COMP_ON_AMPS:
                state["on_s"] += dt
            state["energy_ws"] += MAINS_V * amps * dt
    state["last_t"] = t

def on_connect(client, userdata, flags, reason_code, properties):
    print("Connected to broker, code:", reason_code)
    client.subscribe(TOPIC_IN)

def on_message(client, userdata, msg):
    data = json.loads(msg.payload.decode())
    temp = data["temp"]
    if temp < -50:                           # ignore sensor error readings
        return
    door_open = (data["door"] == 1)
    update_energy(data["t"], data["current"])

    duty = 0.0
    if state["total_s"] > 0:
        duty = 100.0 * state["on_s"] / state["total_s"]
    energy_wh = state["energy_ws"] / 3600.0

    if temp >= T_UNSAFE:
        status, eta = "UNSAFE", 0.0
    elif door_open:
        status, eta = "WARMING", time_to_unsafe(temp, K_OPEN)
    else:
        status, eta = "OK", None

    result = {
        "t": data["t"],
        "temp": temp,
        "status": status,
        "eta_s": None if eta is None else round(eta),
        "duty_pct": round(duty, 1),
        "energy_wh": round(energy_wh, 2),
    }
    client.publish(TOPIC_OUT, json.dumps(result))
    print(result)

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT)
client.loop_forever()