// SerialSathi example: JSON telemetry over UART (Arduino / ESP32).
// NOTE: Not yet tested on physical hardware. Pin choices are examples —
// adjust them for your board and sensors.
//
// Monitor with:  serialsathi monitor --port <PORT> --baud 115200

// Example pins (ESP32): DHT22 data -> GPIO4, MQ-2 analog -> GPIO34,
// HC-SR04 trig -> GPIO5, echo -> GPIO18.
const int GAS_PIN = 34;
const int TRIG_PIN = 5;
const int ECHO_PIN = 18;

float readDistanceCm() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  long duration = pulseIn(ECHO_PIN, HIGH, 30000);
  return duration * 0.0343f / 2.0f;
}

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
}

void loop() {
  // Replace these placeholders with your real sensor library reads
  // (e.g. DHT22 temperature/humidity).
  float temperature = 29.5;  // placeholder
  float humidity = 56.0;     // placeholder
  int gas = analogRead(GAS_PIN);
  float distance = readDistanceCm();

  Serial.print("{\"temperature\":");
  Serial.print(temperature, 1);
  Serial.print(",\"humidity\":");
  Serial.print(humidity, 1);
  Serial.print(",\"gas\":");
  Serial.print(gas);
  Serial.print(",\"distance\":");
  Serial.print(distance, 1);
  Serial.println("}");
  delay(1000);
}
