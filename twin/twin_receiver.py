import csv
import json
import math
import os
import paho.mqtt.client as mqtt

BROKER = "broker.hivemq.com"
PORT = 1883
BASE = "mariam-p19-cold-chain-digital-twin"
TOPIC_IN = BASE + "/telemetry"
TOPIC_OUT = BASE + "/twin"
TOPIC_CMD = BASE + "/cmd"
CSV_FILE = "fridge_dataset.csv"

T_AMB = 25.0         # ambient temperature, C
T_UNSAFE = 8.0       # unsafe temperature limit, C
K_OPEN = 0.002       # cooling-law constant with door open, 1/s
K_CLOSED = 0.0005    # cooling-law constant with door closed, 1/s
MAINS_V = 220.0      # assumed supply voltage, V
COMP_ON_AMPS = 1.0   # current above this = compressor running

state = {
    "last_t": None, "on_s": 0.0, "total_s": 0.0, "energy_ws": 0.0,
    "t_pred": None, "sq_err_sum": 0.0, "n": 0
}

def time_to_unsafe(t_now, k):
    if t_now >= T_UNSAFE:
        return 0.0
    return -math.log((T_UNSAFE - T_AMB) / (t_now - T_AMB)) / k

def update_twin_and_energy(t, amps, temp_meas, door_open):
    last = state["last_t"]
    if last is not None and t < last:        # ESP32 restarted
        state.update(on_s=0.0, total_s=0.0, energy_ws=0.0, t_pred=None, sq_err_sum=0.0, n=0)
        last = None

    dt = 0.0
    if last is not None:
        dt = t - last
        if 0 < dt < 30:
            state["total_s"] += dt
            if amps > COMP_ON_AMPS:
                state["on_s"] += dt
            state["energy_ws"] += MAINS_V * amps * dt
    state["last_t"] = t

    if state["t_pred"] is None or dt <= 0 or dt >= 30:
        state["t_pred"] = temp_meas
        pred_now = temp_meas
    else:
        k = K_OPEN if door_open else K_CLOSED
        comp_cool = 0.02 if amps > COMP_ON_AMPS else 0.0
        dT = k * (T_AMB - state["t_pred"]) - comp_cool
        pred_now = state["t_pred"] + dT * dt
        err = temp_meas - pred_now
        state["sq_err_sum"] += err * err
        state["n"] += 1
        state["t_pred"] = 0.7 * pred_now + 0.3 * temp_meas

    rmse = math.sqrt(state["sq_err_sum"] / state["n"]) if state["n"] > 0 else 0.0
    return pred_now, rmse

def log_csv(row):
    file_exists = os.path.isfile(CSV_FILE)
    with open(CSV_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["t", "temp", "pred_temp", "rmse", "hum", "door", "current", "status", "eta_s", "duty_pct", "energy_wh"])
        writer.writerow(row)

def on_connect(client, userdata, flags, reason_code, properties):
    print("Connected to broker, code:", reason_code)
    client.subscribe(TOPIC_IN)

def on_message(client, userdata, msg):
    data = json.loads(msg.payload.decode())
    temp = data["temp"]
    if temp < -50:
        return
    door_open = (data["door"] == 1)
    pred_now, rmse = update_twin_and_energy(data["t"], data["current"], temp, door_open)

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

    # تحكم استباقي: لو الخطر فاضل له أقل من 5 دقايق (300 ثانية) شغّل المروحة من بدري
    if status == "UNSAFE" or (eta is not None and eta < 300):
        client.publish(TOPIC_CMD, json.dumps({"fan": 1, "alarm": 1}))
    elif status == "OK" and temp < 5.0:
        client.publish(TOPIC_CMD, json.dumps({"fan": 0, "alarm": 0}))

    result = {
        "t": data["t"],
        "temp": temp,
        "pred_temp": round(pred_now, 2),
        "rmse": round(rmse, 3),
        "status": status,
        "eta_s": None if eta is None else round(eta),
        "duty_pct": round(duty, 1),
        "energy_wh": round(energy_wh, 2),
    }
    client.publish(TOPIC_OUT, json.dumps(result))
    log_csv([data["t"], temp, result["pred_temp"], result["rmse"], data.get("hum", 0), data["door"], data["current"], status, result["eta_s"], result["duty_pct"], result["energy_wh"]])
    print(result)

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT)
client.loop_forever()
