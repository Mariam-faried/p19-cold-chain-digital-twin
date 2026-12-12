#include <WiFi.h>
#include <PubSubClient.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <DHT.h>
#define ONE_WIRE_PIN 4
#define DHT_PIN 15
#define DOOR_PIN 14
#define CURRENT_PIN 34
#define BUZZER_PIN 25
#define RELAY_PIN 26

const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASS = "";
const char* MQTT_SERVER = "broker.hivemq.com";
const int MQTT_PORT = 1883;
const char* TOPIC_DATA = "mariam-p19-cold-chain-digital-twin/telemetry";  

const float WARN_TEMP = 6.0;
const float ALARM_TEMP = 8.0;
const unsigned long DOOR_LIMIT = 10000;

unsigned long doorOpenSince = 0;
unsigned long lastMqttTry = 0;

OneWire oneWire(ONE_WIRE_PIN);
DallasTemperature sensors(&oneWire);
DHT dht(DHT_PIN, DHT22);
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

void tryMQTT() {
  lastMqttTry = millis();
  Serial.print("Connecting to MQTT...");
  String clientId = "esp32-p19-" + String(random(0xffff), HEX);
  if (mqtt.connect(clientId.c_str())) {
    Serial.println("connected");
  } else {
    Serial.print("failed, state=");
    Serial.println(mqtt.state());
  }
}

void setup() {
  Serial.begin(115200);
  sensors.begin();
  dht.begin();
  pinMode(DOOR_PIN, INPUT_PULLUP);
  pinMode(RELAY_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  Serial.print("Connecting to WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASS, 6);
  while (WiFi.status() != WL_CONNECTED) {
    delay(250);
    Serial.print(".");
  }
  Serial.println();
  Serial.print("WiFi connected, IP: ");
  Serial.println(WiFi.localIP());

  mqtt.setServer(MQTT_SERVER, MQTT_PORT);
  tryMQTT();
}

void loop() {
  if (!mqtt.connected() && millis() - lastMqttTry > 5000) tryMQTT();
  mqtt.loop();

float t0 = sensors.getTempCByIndex(0);
float t1 = sensors.getTempCByIndex(1);
float tempIn = max(t0, t1);   // أسوأ حالة (أسخن نقطة)
  float hum = dht.readHumidity();
  bool doorOpen = (digitalRead(DOOR_PIN) == HIGH);
  int raw = analogRead(CURRENT_PIN);
  float amps = raw * 5.0 / 4095.0;

  if (doorOpen) {
    if (doorOpenSince == 0) doorOpenSince = millis();
  } else {
    doorOpenSince = 0;
  }
  bool doorTooLong = (doorOpenSince != 0) && (millis() - doorOpenSince > DOOR_LIMIT);

  bool fanOn = (tempIn > WARN_TEMP);
  bool alarmOn = (tempIn > ALARM_TEMP) || doorTooLong;

  digitalWrite(RELAY_PIN, fanOn ? HIGH : LOW);
  if (alarmOn) tone(BUZZER_PIN, 1000);
  else noTone(BUZZER_PIN);

  char msg[160];
  snprintf(msg, sizeof(msg),
  "{\"t\":%lu,\"temp\":%.2f,\"hum\":%.1f,\"door\":%d,\"current\":%.2f,\"fan\":%d,\"alarm\":%d}",
  millis() / 1000, tempIn, hum, doorOpen ? 1 : 0, amps, fanOn ? 1 : 0, alarmOn ? 1 : 0);
  if (mqtt.connected()) mqtt.publish(TOPIC_DATA, msg);

  Serial.println(msg);
  delay(1000);
}
