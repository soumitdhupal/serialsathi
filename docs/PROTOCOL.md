# SerialSathi binary protocol

A small framed format for telemetry over noisy UART links. Text lines
(JSON / key=value / CSV) remain the default; use binary frames when you need
integrity checking and resynchronisation.

## Frame layout

All multi-byte integers are little-endian.

| Bytes | Field   | Notes                                        |
|-------|---------|----------------------------------------------|
| 2     | Header  | Fixed `0xAA 0x55`                            |
| 1     | Version | Currently `1`                                |
| 1     | Type    | `0x01` telemetry, `0x02` heartbeat           |
| 2     | Seq     | Sequence number, wraps at 65535              |
| 2     | Length  | Payload length, max 4096                     |
| N     | Payload | UTF-8 JSON object of channel values          |
| 2     | CRC16   | CRC-16/CCITT-FALSE over `version .. payload`  |

## CRC

CRC-16/CCITT-FALSE: polynomial `0x1021`, initial value `0xFFFF`, no input or
output reflection, no final XOR. Check value: CRC of ASCII `"123456789"` is
`0x29B1`.

## Decoder behaviour

The decoder (`serialsathi.protocol.FrameDecoder`) is incremental — feed it
arbitrary byte chunks from the UART. It:

- scans for the `AA 55` header and drops noise bytes before it,
- waits for more bytes on truncated frames instead of erroring,
- rejects frames with a bad version, oversized length or CRC mismatch,
- resynchronises after a corrupt frame so the next valid frame is recovered,
- tracks `frames_ok`, `frames_bad_crc` and `bytes_dropped` counters.

## Example

Python:

```python
from serialsathi.protocol import FrameDecoder, encode_telemetry

frame = encode_telemetry({"temperature": 31.2, "gas": 210}, seq=7)
packets = FrameDecoder().feed(b"noise" + frame)
print(packets[0].json())  # {'temperature': 31.2, 'gas': 210}
```

Firmware: see `examples/esp32_binary_frame.ino` (not yet tested on physical
hardware).
