# BedJet Home Assistant Integration - Enhanced v2.0

**Comprehensive reverse-engineered Bluetooth Low Energy (BLE) control system for BedJet V2/V3**

This is a complete rewrite of the BedJet Home Assistant integration with full protocol support based on extensive reverse engineering of the BedJet V2/V3 BLE protocol.

## 🎉 What's New in v2.0

### Complete Protocol Implementation
- ✅ Full status packet decoding (30+ fields)
- ✅ All temperature readings (outlet, target, ambient)
- ✅ Enhanced fan control (5-100% in 5% increments)
- ✅ Biorhythm program support (M1, M2, M3)
- ✅ Runtime management
- ✅ Clock synchronization
- ✅ Notification handling
- ✅ Dual-zone detection
- ✅ Diagnostic/debug commands

### Developer Tools
- 🔧 Interactive diagnostic tool for testing
- 📊 Real-time status monitoring
- 🔍 Raw packet inspection
- 📝 Status logging and export
- 🧪 Command testing interface

### Better Code Quality
- 🏗️ Clean, modular architecture
- 📚 Comprehensive documentation
- 🎯 Type hints and dataclasses
- 🔒 Robust error handling
- 📖 Detailed protocol specification

## 📁 Repository Structure

```
├── bedjet_enhanced.py          # Core BLE library with full protocol
├── bedjet_mqtt_bridge.py       # MQTT bridge for Home Assistant
├── bedjet_diagnostic.py        # Interactive testing tool
├── bedjet.py                   # Legacy implementation (kept for reference)
├── PROTOCOL.md                 # Complete protocol documentation
├── README_ENHANCED.md          # This file
├── config.json.example         # Configuration template
├── homeassistant_config.yaml   # Home Assistant YAML config
├── requirements.txt            # Python dependencies
└── LICENSE
```

## 🚀 Quick Start

### Prerequisites

- Raspberry Pi or Linux system with Bluetooth LE support
- Python 3.7+
- BedJet V2 or V3 device
- Home Assistant with MQTT broker

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/Home-Assistant-Bedjet.git
   cd Home-Assistant-Bedjet
   ```

2. **Install dependencies**
   ```bash
   pip3 install -r requirements.txt
   ```

3. **Find your BedJet MAC address**
   ```bash
   sudo hcitool lescan
   # Look for device named "BEDJET-XXXX"
   # Press Ctrl+C to stop scanning
   ```

4. **Create configuration file**
   ```bash
   cp config.json.example config.json
   nano config.json
   ```

   Edit `config.json` with your settings:
   ```json
   {
     "mqtt_broker": "homeassistant.local",
     "mqtt_port": 1883,
     "mqtt_user": "homeassistant",
     "mqtt_password": "your_password",
     "mqtt_topic_prefix": "bedjet",
     "bedjet_mac": "XX:XX:XX:XX:XX:XX",
     "bedjet_name": "BEDJET",
     "use_fahrenheit": true
   }
   ```

5. **Test the connection**
   ```bash
   python3 bedjet_diagnostic.py -m XX:XX:XX:XX:XX:XX
   ```

6. **Run the MQTT bridge**
   ```bash
   python3 bedjet_mqtt_bridge.py -c config.json
   ```

### Home Assistant Configuration

Add the contents of `homeassistant_config.yaml` to your Home Assistant configuration, replacing `[BEDJET_NAME]` with your device name (e.g., `BEDJET-2E20`).

Restart Home Assistant and you'll have:
- Climate entity with full control
- Temperature sensors (actual, target, ambient)
- Fan speed control
- Runtime management
- Mode selection
- Biorhythm preset activation

## 📚 Documentation

### Protocol Documentation

See [PROTOCOL.md](PROTOCOL.md) for complete BLE protocol specification including:
- GATT service and characteristic UUIDs
- Command packet structures
- Status packet format (30-byte detailed breakdown)
- All button codes and mode values
- Temperature encoding/decoding formulas
- Fan speed calculations
- Validation rules

### Library API

#### BedjetDevice Class

```python
from bedjet_enhanced import BedjetDevice

# Create device instance
bedjet = BedjetDevice(
    mac_address="XX:XX:XX:XX:XX:XX",
    status_callback=my_callback  # Optional
)

# Connect
bedjet.connect()

# Control methods
bedjet.set_mode('heat')                    # off, cool, heat, turbo, dry, ext_heat
bedjet.set_temp_fahrenheit(72)             # 66-109°F
bedjet.set_temp_celsius(22)                # 19-43°C
bedjet.set_fan_speed(50)                   # 5-100% in 5% increments
bedjet.set_runtime(2, 30)                  # 2 hours 30 minutes
bedjet.set_clock(14, 30)                   # 2:30 PM

# Button controls
bedjet.fan_up()
bedjet.fan_down()
bedjet.temp_up()
bedjet.temp_down()

# Biorhythm presets
bedjet.activate_preset(1)                  # M1, M2, or M3

# Advanced
bedjet.request_status()
bedjet.acknowledge_notification()

# Disconnect
bedjet.disconnect()
```

#### Status Packet

```python
def status_callback(status):
    print(f"Mode: {status.mode_name}")
    print(f"Temp: {status.actual_temp_fahrenheit}°F")
    print(f"Target: {status.target_temp_fahrenheit}°F")
    print(f"Fan: {status.fan_speed_percent}%")
    print(f"Time: {status.time_remaining_hrs}h {status.time_remaining_mins}m")

    # Get as dictionary
    data = status.to_dict()
```

## 🔧 Diagnostic Tool

The interactive diagnostic tool is perfect for:
- Testing your BedJet connection
- Exploring all features
- Reverse engineering additional protocol details
- Debugging issues
- Logging status data

### Usage

```bash
python3 bedjet_diagnostic.py -m XX:XX:XX:XX:XX:XX
```

### Features

- **Real-time monitoring**: Watch status updates live
- **Complete control**: Test every command
- **Raw packet inspection**: View hex data for reverse engineering
- **Status logging**: Export JSON logs for analysis
- **Interactive menu**: Easy to use, no coding required

## 🏠 MQTT Topics

The MQTT bridge publishes to and subscribes from these topics:

### Published (Status)

- `bedjet/[NAME]/mode` - Current mode (off, heat, cool, etc.)
- `bedjet/[NAME]/actual_temp` - Outlet air temperature
- `bedjet/[NAME]/target_temp` - Target temperature
- `bedjet/[NAME]/ambient_temp` - Room temperature
- `bedjet/[NAME]/fan_speed` - Fan speed percentage
- `bedjet/[NAME]/time_remaining_hrs` - Hours remaining
- `bedjet/[NAME]/time_remaining_mins` - Minutes remaining
- `bedjet/[NAME]/time_remaining_secs` - Seconds remaining
- `bedjet/[NAME]/time_remaining_total` - Total seconds
- `bedjet/[NAME]/time_remaining_string` - Formatted "H:MM:SS"
- `bedjet/[NAME]/bio_sequence_step` - Biorhythm step
- `bedjet/[NAME]/notify_code` - Notification code
- `bedjet/[NAME]/is_dual_zone` - Dual zone enabled
- `bedjet/[NAME]/status_json` - Complete status as JSON
- `bedjet/[NAME]/availability` - Online/offline status

### Subscribed (Commands)

- `bedjet/[NAME]/set_mode` - Set mode (payload: off, cool, heat, turbo, dry, ext_heat)
- `bedjet/[NAME]/set_temp` - Set temperature (payload: number)
- `bedjet/[NAME]/set_temp_c` - Set temperature in Celsius (payload: number)
- `bedjet/[NAME]/set_fan` - Set fan speed (payload: 5-100)
- `bedjet/[NAME]/set_runtime` - Set runtime (payload: minutes or "HH:MM")
- `bedjet/[NAME]/control` - Button controls (payload: fan_up, fan_down, temp_up, temp_down)
- `bedjet/[NAME]/preset` - Activate preset (payload: m1, m2, m3)
- `bedjet/[NAME]/command` - Advanced commands (payload: status, ack_notification)

## 🔬 Reverse Engineering Insights

This implementation is based on comprehensive reverse engineering:

### Sources

1. **ESPHome BedJet Component**
   - Most complete open-source implementation
   - Detailed packet codec
   - Status packet structure definition

2. **Community Projects**
   - Original Home-Assistant-Bedjet by pjt0620
   - Various GitHub forks and contributions
   - Home Assistant community discussions

3. **Protocol Analysis**
   - BLE packet sniffing
   - iOS app analysis
   - Pattern recognition in status updates
   - Trial and error testing

### Key Discoveries

- **UUID Pattern**: The characteristic UUID suffix `4265644a6574` is "BedJet" in ASCII!
- **Temperature Encoding**: Two different schemes exist (V2 legacy vs V3 simple)
- **Fan Speed**: Always 20 steps (0-19) representing 5-100% in 5% increments
- **Status Packet**: 30-31 bytes with packed bitfields
- **Mode Detection**: Multiple methods exist (byte 9 vs bytes 13-14)
- **Biorhythm Support**: Programs stored in device, activated via M1/M2/M3 buttons
- **Magic Commands**: Hidden diagnostic commands (0x40-0x43, 0x52)

### Temperature Formulas

**V3/ESPHome Method (Recommended)**
```python
# Celsius to step
step = celsius * 2

# Step to Fahrenheit
fahrenheit = (step * 0.9) + 32
```

**V2 Legacy Method**
```python
# Fahrenheit to byte
byte = int((temp_f - 60) / 9) + (temp_f - 66) + 0x26

# Byte to Fahrenheit
temp_f = round(((byte - 0x26) + 66) - ((byte - 0x26) / 9))
```

## 🐛 Troubleshooting

### Connection Issues

**Problem**: Cannot connect to BedJet

**Solutions**:
1. Verify Bluetooth is enabled: `sudo systemctl status bluetooth`
2. Check BedJet is in range and powered on
3. Try pairing manually: `sudo bluetoothctl` then `pair XX:XX:XX:XX:XX:XX`
4. Restart Bluetooth: `sudo systemctl restart bluetooth`
5. Check for interference from other BLE devices

### MQTT Issues

**Problem**: No data appearing in Home Assistant

**Solutions**:
1. Verify MQTT broker is running
2. Check credentials in config.json
3. Test MQTT with mosquitto_sub: `mosquitto_sub -h homeassistant.local -t 'bedjet/#' -u homeassistant -P password`
4. Check bridge logs for errors

### Status Not Updating

**Problem**: Status shows old data

**Solutions**:
1. Request manual update via diagnostic tool
2. Check BedJet is actually on (it doesn't send updates when off)
3. Restart the MQTT bridge
4. Check for BLE connection drops in logs

## 🔒 Security Considerations

**Important**: The BedJet protocol has no authentication or encryption!

- Any device in BLE range can control your BedJet
- Consider physical security of your BedJet
- Use network segmentation for the MQTT bridge
- Monitor for unexpected connections
- Consider MAC address filtering at the application level

## 🤝 Contributing

Contributions welcome! Areas of interest:

- Testing with BedJet V2 (most testing done on V3)
- Additional reverse engineering
- Biorhythm program reading/writing
- WiFi feature support (if useful)
- Integration improvements
- Bug fixes and testing

## 📄 License

MIT License - See LICENSE file

## 🙏 Acknowledgments

- **ESPHome Team** - For the comprehensive BedJet component
- **pjt0620** - For the original Home-Assistant-Bedjet project
- **BedJet Community** - For testing and feedback
- **Reverse Engineering Community** - For tools and techniques

## 📞 Support

- **Issues**: Use GitHub Issues for bugs and feature requests
- **Discussions**: Use GitHub Discussions for questions
- **Protocol Questions**: See PROTOCOL.md

## 🗺️ Roadmap

- [ ] Systemd service file for auto-start
- [ ] Docker container support
- [ ] Native Home Assistant integration (no MQTT)
- [ ] Biorhythm program reading/writing
- [ ] Multi-BedJet support (dual zone)
- [ ] Web UI for configuration
- [ ] Enhanced error recovery
- [ ] Firmware update support

## 📊 Version History

### v2.0.0 (2025-01-23)
- Complete rewrite with full protocol support
- Enhanced library with all documented features
- Interactive diagnostic tool
- Comprehensive documentation
- Better error handling
- Type hints and modern Python

### v0.0.2 (Original)
- Basic mode, temp, fan control
- Simple status monitoring
- MQTT bridge
- V3 support

---

**Made with ❤️ through reverse engineering**

For detailed protocol information, see [PROTOCOL.md](PROTOCOL.md)
