// SerialSathi example: binary CRC16-framed telemetry (ESP32 / Arduino).
// NOTE: Not yet tested on physical hardware.
//
// Frame: AA 55 | version | type | seq u16 LE | len u16 LE | payload | CRC16 u16 LE
// CRC is CRC-16/CCITT-FALSE over (version .. payload). See docs/PROTOCOL.md.

uint16_t crc16(const uint8_t *data, size_t len) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < len; i++) {
    crc ^= (uint16_t)data[i] << 8;
    for (int bit = 0; bit < 8; bit++) {
      crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021)
                           : (uint16_t)(crc << 1);
    }
  }
  return crc;
}

void sendTelemetryFrame(const char *jsonPayload, uint16_t seq) {
  uint16_t len = strlen(jsonPayload);
  uint8_t header[6] = {1, 0x01,
                       (uint8_t)(seq & 0xFF), (uint8_t)(seq >> 8),
                       (uint8_t)(len & 0xFF), (uint8_t)(len >> 8)};
  // CRC covers header + payload; compute in two passes without a big buffer.
  uint16_t crc = crc16(header, sizeof(header));
  // Continue the CRC over the payload.
  for (uint16_t i = 0; i < len; i++) {
    crc ^= (uint16_t)(uint8_t)jsonPayload[i] << 8;
    for (int bit = 0; bit < 8; bit++) {
      crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021)
                           : (uint16_t)(crc << 1);
    }
  }
  Serial.write(0xAA);
  Serial.write(0x55);
  Serial.write(header, sizeof(header));
  Serial.write((const uint8_t *)jsonPayload, len);
  Serial.write(crc & 0xFF);
  Serial.write(crc >> 8);
}

uint16_t sequence = 0;

void setup() { Serial.begin(115200); }

void loop() {
  // Placeholder values — replace with real sensor reads.
  char payload[96];
  snprintf(payload, sizeof(payload),
           "{\"temperature\":%.1f,\"humidity\":%.1f,\"gas\":%d}",
           29.5, 56.0, analogRead(34));
  sendTelemetryFrame(payload, sequence++);
  delay(1000);
}
