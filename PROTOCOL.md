# BedJet V2/V3 Bluetooth Low Energy Protocol Documentation

This document provides a comprehensive reverse-engineered specification of the BedJet V2 and V3 Bluetooth Low Energy (BLE) protocol.

## Overview

The BedJet uses Bluetooth 4.0 Low Energy (BLE) for communication. The device uses custom GATT services and characteristics for control and status monitoring.

## Bluetooth GATT Services and Characteristics

### Service UUID
- **BEDJET_SERVICE_UUID**: `00001000-bed0-0080-aa55-4265644a6574`

### Characteristic UUIDs

| UUID | Name | Access | Purpose |
|------|------|--------|---------|
| `00002000-bed0-0080-aa55-4265644a6574` | BEDJET_STATUS | Read, Notify | Receive status updates |
| `00002001-bed0-0080-aa55-4265644a6574` | BEDJET_NAME | Read | Device name |
| `00002004-bed0-0080-aa55-4265644a6574` | BEDJET_COMMAND | Write | Send commands |

**Note**: The UUID suffix `4265644a6574` is ASCII for "BedJet"!

## Command Protocol

Commands are sent to the **BEDJET_COMMAND** characteristic (`00002004-bed0-0080-aa55-4265644a6574`).

### Command Packet Structure

```
[data_length, command, data[0], data[1]]
```

- **data_length**: Total length of the packet (excluding data_length byte)
- **command**: Command type (see BedjetCommand enum)
- **data[0-1]**: Command-specific parameters (0-2 bytes)

### BedjetCommand Enumeration

| Command | Value | Description |
|---------|-------|-------------|
| CMD_BUTTON | 0x01 | Simulate button press |
| CMD_SET_RUNTIME | 0x02 | Set runtime duration |
| CMD_SET_TEMP | 0x03 | Set target temperature |
| CMD_STATUS | 0x06 | Request status update |
| CMD_SET_FAN | 0x07 | Set fan speed |
| CMD_SET_CLOCK | 0x08 | Set device time |

## Button Commands (CMD_BUTTON = 0x01)

Format: `[0x01, button_code]`

### Mode Buttons

| Button | Code | Description | Max Runtime |
|--------|------|-------------|-------------|
| BTN_OFF | 0x01 | Turn off / Standby mode | - |
| BTN_COOL | 0x02 | Cool mode (fan only) | Unlimited |
| BTN_HEAT | 0x03 | Heat mode | 4 hours |
| BTN_TURBO | 0x04 | Turbo heat mode | Limited |
| BTN_DRY | 0x05 | Dry mode (high speed, no heat) | Unlimited |
| BTN_EXTHT | 0x06 | Extended heat mode | 10 hours |

### Control Buttons

| Button | Code | Description |
|--------|------|-------------|
| (Fan Up) | 0x10 | Increase fan speed by 5% |
| (Fan Down) | 0x11 | Decrease fan speed by 5% |
| (Temp Up) | 0x12 | Increase temperature |
| (Temp Down) | 0x13 | Decrease temperature |

### Memory Preset Buttons (Biorhythm Programs)

| Button | Code | Description |
|--------|------|-------------|
| BTN_M1 | 0x20 | Activate biorhythm program 1 |
| BTN_M2 | 0x21 | Activate biorhythm program 2 |
| BTN_M3 | 0x22 | Activate biorhythm program 3 |

### Magic Commands (Diagnostic/Special)

| Button | Code | Description |
|--------|------|-------------|
| MAGIC_DEBUG_ON | 0x40 | Enable debug mode |
| MAGIC_DEBUG_OFF | 0x41 | Disable debug mode |
| MAGIC_CONNTEST | 0x42 | Connection test |
| MAGIC_UPDATE | 0x43 | Firmware update mode |
| MAGIC_NOTIFY_ACK | 0x52 | Acknowledge notification |

## Temperature Commands (CMD_SET_TEMP = 0x03)

Format: `[0x03, temp_step]`

### Temperature Encoding

- **Unit**: Temperature steps (1 step = 0.5°C)
- **Formula**: `temp_step = temperature_celsius × 2`
- **Range**:
  - Celsius: ~19°C to 43°C (38-86 steps)
  - Fahrenheit: 66°F to 109°F

### Fahrenheit Conversion (from existing code)
```python
# Encoding (Fahrenheit to byte)
temp_byte = (int((temp_f - 60) / 9) + (temp_f - 66)) + 0x26

# Decoding (byte to Fahrenheit)
temp_f = round(((byte_value - 0x26) + 66) - ((byte_value - 0x26) / 9))
```

### Celsius Conversion (ESPHome method)
```python
# Encoding
temp_step = temp_celsius * 2

# Decoding
temp_celsius = temp_step / 2
# Or: temp_fahrenheit = (temp_step * 0.9) + 32
```

## Fan Speed Commands (CMD_SET_FAN = 0x07)

Format: `[0x07, fan_step]`

### Fan Speed Encoding

- **Range**: 0-19 (20 steps total)
- **Percentage**: `5% + (fan_step × 5%)`
- **Valid speeds**: 5%, 10%, 15%, 20%, ... 95%, 100%

### Conversion Formulas
```python
# Percentage to step
fan_step = (percentage / 5) - 1

# Step to percentage
percentage = 5 + (fan_step * 5)
```

## Runtime Commands (CMD_SET_RUNTIME = 0x02)

Format: `[0x02, hours, minutes]`

- **hours**: 0-10 (depending on mode)
- **minutes**: 0-59

Example: Set 2 hours 30 minutes: `[0x02, 0x02, 0x1E]`

## Clock Setting (CMD_SET_CLOCK = 0x08)

Format: `[0x08, hours, minutes]`

- **hours**: 0-23 (24-hour format)
- **minutes**: 0-59

## Status Packet Structure

Status packets are received via notifications on the **BEDJET_STATUS** characteristic.

### Packet Format

The status packet is 30-31 bytes with the following structure:

| Offset | Field | Type | Description |
|--------|-------|------|-------------|
| 0 | is_partial | uint8 | 0x00 = complete, 0x01 = partial (requires read) |
| 1 | packet_format | uint8 | 0x05 = DEBUG, 0x56 = V3_HOME |
| 2 | expecting_length | uint8 | Expected total length |
| 3 | packet_type | uint8 | 0x01 = STATUS, 0x02 = DEBUG |
| 4 | time_remaining_hrs | uint8 | Hours remaining in current program |
| 5 | time_remaining_mins | uint8 | Minutes remaining |
| 6 | time_remaining_secs | uint8 | Seconds remaining |
| 7 | actual_temp_step | uint8 | Actual outlet air temperature (×2 = °C) |
| 8 | target_temp_step | uint8 | Target temperature (×2 = °C) |
| 9 | mode | uint8 | Current operating mode |
| 10 | fan_step | uint8 | Current fan speed (0-19) |
| 11 | max_hrs | uint8 | Maximum runtime hours for current mode |
| 12 | max_mins | uint8 | Maximum runtime minutes |
| 13 | min_temp_step | uint8 | Minimum allowed temperature |
| 14 | max_temp_step | uint8 | Maximum allowed temperature |
| 15-16 | turbo_time | uint16 | Turbo mode time remaining (seconds) |
| 17 | ambient_temp_step | uint8 | Ambient room temperature (×2 = °C) |
| 18 | shutdown_reason | uint8 | Last shutdown reason code |
| 19-24 | (unused) | - | Reserved/unused fields |
| 25 | dual_zone_flags | uint8 | Dual zone configuration flags |
| 26 | update_phase | uint8 | Firmware update status |
| 27 | flags_packed | uint8 | Packed boolean flags |
| 28 | bio_sequence_step | uint8 | Current biorhythm sequence step |
| 29 | notify_code | uint8 | Notification/alert code |

### Operating Mode Values

| Mode | Value | Description |
|------|-------|-------------|
| MODE_STANDBY | 0x00 | Off/Standby |
| MODE_HEAT | 0x01 | Heat mode |
| MODE_TURBO | 0x02 | Turbo heat |
| MODE_EXTHT | 0x03 | Extended heat |
| MODE_COOL | 0x04 | Cool/fan only |
| MODE_DRY | 0x05 | Dry mode |
| MODE_WAIT | 0x06 | Biorhythm wait step |

### Mode Detection (Legacy Method)

The original implementation uses bytes 13 and 14 for mode detection:

```python
if value[14] == 0x50 and value[13] == 0x14:
    mode = "off"
if value[14] == 0x34:
    mode = "cool"
if value[14] == 0x56:
    mode = "turbo"
if value[14] == 0x50 and value[13] == 0x2d:
    mode = "heat"
if value[14] == 0x3e:
    mode = "dry"
if value[14] == 0x43:
    mode = "ext ht"
```

**Note**: This method appears less reliable than using byte 9 (mode field).

### Notification Codes

| Code | Name | Description |
|------|------|-------------|
| 0x00 | NOTIFY_NONE | No notification |
| 0x01 | NOTIFY_FILTER | Filter maintenance required |
| 0x02 | NOTIFY_UPDATE | Firmware update available |
| 0x03 | NOTIFY_UPDATE_FAIL | Firmware update failed |
| 0x04 | NOTIFY_UPDATE_SUCCESS | Firmware update successful |
| 0x05 | NOTIFY_BIO_CLOCK_NOT_SET | Biorhythm clock not configured |
| 0x06 | NOTIFY_BIO_FAIL_PREREQUIRE | Biorhythm prerequisite not met |
| 0x07 | NOTIFY_BIO_FAIL_TOO_LONG | Biorhythm program too long |

## Packet Validation

### Valid Ranges (ESPHome Implementation)

- **mode**: < 7
- **target_temp_step**: 38-86 (19°C - 43°C)
- **actual_temp_step**: 1-100 (0.5°C - 50°C)
- **ambient_temp_step**: 1-100
- **fan_step**: 0-19

Packets outside these ranges should be considered invalid or corrupted.

## Communication Flow

### Initialization Sequence

1. Connect to BedJet device via BLE (MAC address or scan)
2. Discover GATT services and characteristics
3. Read device name from BEDJET_NAME characteristic
4. Subscribe to BEDJET_STATUS characteristic for notifications
5. Send CMD_STATUS to request initial status

### Command Sending

1. Construct command packet according to format
2. Write packet to BEDJET_COMMAND characteristic
3. Wait for status notification confirming change

### Status Monitoring

1. Subscribe to BEDJET_STATUS notifications
2. Parse incoming status packets
3. Handle partial packets by reading BEDJET_STATUS characteristic
4. Extract and process all relevant fields

## Protocol Differences: V2 vs V3

Based on research, both V2 and V3 use similar protocols, but:

- **V3** uses packet_format = 0x56 (V3_HOME)
- **V2** may use different packet formats
- Some advanced features (dual zone, biorhythm) may be V3-only
- Core commands (mode, temp, fan, runtime) are compatible

## Implementation Notes

### Temperature Precision

Two different temperature encoding schemes exist:

1. **Legacy/V2**: Complex formula involving offsets (0x26) and division by 9
2. **V3/ESPHome**: Simple 2× multiplier (step = °C × 2)

The V3 method is cleaner and recommended for new implementations.

### Fan Speed

- Always in 5% increments
- Minimum: 5% (step 0)
- Maximum: 100% (step 19)
- Invalid steps should be clamped to 0-19 range

### Biorhythm Programs

- Stored in device memory (M1, M2, M3)
- Programs can contain multiple temperature/time steps
- Configuration done via official app (not via direct BLE commands)
- Activation via BTN_M1, BTN_M2, BTN_M3 commands

### Notifications

The device may send notifications (notify_code in status packet) for:
- Filter maintenance
- Firmware updates
- Configuration issues

Acknowledge with MAGIC_NOTIFY_ACK command.

## Security Considerations

- No authentication or encryption observed in protocol
- Any device in BLE range can control BedJet
- Consider implementing MAC address filtering at application level
- Monitor for unexpected disconnections

## References

This documentation is based on reverse engineering work from:

- [ESPHome BedJet Component](https://github.com/esphome/esphome/tree/dev/esphome/components/bedjet)
- [Home-Assistant-Bedjet](https://github.com/pjt0620/Home-Assistant-Bedjet)
- Community reverse engineering efforts

## Changelog

- 2025-01-23: Initial comprehensive documentation based on ESPHome and community research
