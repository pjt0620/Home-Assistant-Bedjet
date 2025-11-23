# BedJet Enhanced - Installation Guide

Complete step-by-step installation guide for the BedJet Home Assistant integration.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Hardware Setup](#hardware-setup)
3. [Software Installation](#software-installation)
4. [Configuration](#configuration)
5. [Testing](#testing)
6. [Home Assistant Setup](#home-assistant-setup)
7. [Auto-Start Configuration](#auto-start-configuration)
8. [Troubleshooting](#troubleshooting)

## Prerequisites

### Hardware
- Raspberry Pi (any model with Bluetooth) or Linux system with BLE support
- BedJet V2 or V3 device
- Stable power supply for Raspberry Pi
- Home Assistant installation with MQTT broker

### Software
- Raspbian / Raspberry Pi OS (or any Debian-based Linux)
- Python 3.7 or newer
- Bluetooth Low Energy support
- MQTT broker (Mosquitto recommended)

## Hardware Setup

### 1. Raspberry Pi Preparation

1. **Flash Raspberry Pi OS**
   - Download Raspberry Pi OS Lite (or Desktop)
   - Use Raspberry Pi Imager to flash SD card
   - Enable SSH in imager settings (recommended)

2. **Boot and Update**
   ```bash
   sudo apt update
   sudo apt upgrade -y
   ```

3. **Enable Bluetooth**
   ```bash
   sudo systemctl enable bluetooth
   sudo systemctl start bluetooth
   ```

4. **Verify Bluetooth**
   ```bash
   hciconfig
   # Should show hci0 (or similar)
   ```

### 2. Find BedJet MAC Address

1. **Start BLE scan**
   ```bash
   sudo hcitool lescan
   ```

2. **Look for device named** `BEDJET-XXXX`

3. **Note the MAC address** (format: XX:XX:XX:XX:XX:XX)

4. **Stop scan** with Ctrl+C

Alternative method using `bluetoothctl`:
```bash
bluetoothctl
scan on
# Wait for BEDJET device to appear
# Note the MAC address
scan off
exit
```

## Software Installation

### 1. Install System Dependencies

```bash
# Update package list
sudo apt update

# Install Python and development tools
sudo apt install -y python3 python3-pip python3-dev git

# Install Bluetooth development libraries
sudo apt install -y libglib2.0-dev libboost-python-dev libboost-thread-dev

# Install BlueZ tools (may already be installed)
sudo apt install -y bluez bluez-hcidump
```

### 2. Clone Repository

```bash
cd ~
git clone https://github.com/yourusername/Home-Assistant-Bedjet.git
cd Home-Assistant-Bedjet
```

### 3. Install Python Dependencies

```bash
# Install pygatt and paho-mqtt
pip3 install -r requirements.txt
```

If you encounter build errors with pygatt:
```bash
# Try installing with --no-cache-dir
pip3 install --no-cache-dir pygatt paho-mqtt
```

### 4. Set Bluetooth Permissions

Allow non-root access to Bluetooth (optional but recommended):

```bash
# Add user to bluetooth group
sudo usermod -a -G bluetooth $USER

# Log out and back in for group change to take effect
```

## Configuration

### 1. Create Configuration File

```bash
cp config.json.example config.json
nano config.json
```

### 2. Edit Configuration

Update the following fields:

```json
{
  "mqtt_broker": "homeassistant.local",     // Your Home Assistant IP or hostname
  "mqtt_port": 1883,
  "mqtt_user": "homeassistant",             // Your MQTT username
  "mqtt_password": "your_password_here",    // Your MQTT password
  "mqtt_topic_prefix": "bedjet",
  "bedjet_mac": "XX:XX:XX:XX:XX:XX",       // Your BedJet MAC address
  "bedjet_name": "BEDJET",                  // Will be auto-detected
  "log_level": "INFO",
  "reconnect_delay": 5,
  "use_fahrenheit": true                    // false for Celsius
}
```

Save and exit (Ctrl+X, Y, Enter in nano)

## Testing

### 1. Test Diagnostic Tool

```bash
python3 bedjet_diagnostic.py -m XX:XX:XX:XX:XX:XX
```

This will:
- Connect to your BedJet
- Show interactive menu
- Let you test all commands
- Verify the connection works

Try option 1 to show current status.

**If this works**, your Bluetooth connection is good!

### 2. Test MQTT Bridge

```bash
python3 bedjet_mqtt_bridge.py -c config.json
```

This should:
- Connect to BedJet
- Connect to MQTT broker
- Start publishing status updates

Watch the output for any errors.

### 3. Test MQTT Messages

In another terminal, subscribe to BedJet topics:

```bash
mosquitto_sub -h homeassistant.local -t 'bedjet/#' -u homeassistant -P your_password
```

You should see status updates being published.

### 4. Test Commands

Publish a test command:

```bash
mosquitto_pub -h homeassistant.local -t 'bedjet/BEDJET-XXXX/set_mode' -m 'cool' -u homeassistant -P your_password
```

Your BedJet should switch to cool mode!

## Home Assistant Setup

### 1. Configure MQTT in Home Assistant

Ensure MQTT integration is set up:
- Settings → Devices & Services → Add Integration → MQTT
- Or use auto-discovery if Mosquitto add-on is installed

### 2. Add BedJet Configuration

Edit your `configuration.yaml`:

```bash
nano /config/configuration.yaml
```

Add the contents of `homeassistant_config.yaml`, replacing `[BEDJET_NAME]` with your device name (e.g., `BEDJET-2E20`).

### 3. Restart Home Assistant

- Settings → System → Restart

### 4. Verify Entities

After restart:
- Settings → Devices & Services → MQTT
- Look for BedJet sensors and controls
- Or check: Developer Tools → States → Filter for "bedjet"

## Auto-Start Configuration

### Method 1: Systemd Service (Recommended)

1. **Edit service file**
   ```bash
   nano bedjet.service
   ```

2. **Update paths and user** if needed:
   - Change `/home/pi/` to your path
   - Change `User=pi` to your username

3. **Install service**
   ```bash
   sudo cp bedjet.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable bedjet.service
   sudo systemctl start bedjet.service
   ```

4. **Check status**
   ```bash
   sudo systemctl status bedjet.service
   ```

5. **View logs**
   ```bash
   sudo journalctl -u bedjet.service -f
   ```

### Method 2: Cron on Reboot

Add to crontab:
```bash
crontab -e
```

Add this line:
```
@reboot sleep 30 && cd /home/pi/Home-Assistant-Bedjet && /usr/bin/python3 bedjet_mqtt_bridge.py -c config.json >> /home/pi/bedjet.log 2>&1
```

### Method 3: rc.local

Edit rc.local:
```bash
sudo nano /etc/rc.local
```

Add before `exit 0`:
```bash
(sleep 30 && cd /home/pi/Home-Assistant-Bedjet && /usr/bin/python3 bedjet_mqtt_bridge.py -c config.json) &
```

## Troubleshooting

### Bluetooth Connection Fails

**Error**: `Failed to connect to BedJet`

**Solutions**:
1. Verify MAC address is correct
2. Ensure BedJet is powered on and in range
3. Restart Bluetooth:
   ```bash
   sudo systemctl restart bluetooth
   ```
4. Try manual pairing:
   ```bash
   sudo bluetoothctl
   pair XX:XX:XX:XX:XX:XX
   ```

### Permission Denied Errors

**Error**: `Permission denied` accessing Bluetooth

**Solutions**:
1. Run with sudo (not recommended long-term):
   ```bash
   sudo python3 bedjet_mqtt_bridge.py -c config.json
   ```

2. Or add user to bluetooth group:
   ```bash
   sudo usermod -a -G bluetooth $USER
   # Log out and back in
   ```

### MQTT Connection Fails

**Error**: `Failed to connect to MQTT broker`

**Solutions**:
1. Verify broker is running:
   ```bash
   sudo systemctl status mosquitto
   ```

2. Test with mosquitto_sub:
   ```bash
   mosquitto_sub -h homeassistant.local -t '#' -u homeassistant -P password
   ```

3. Check firewall rules
4. Verify credentials in config.json

### pygatt Installation Fails

**Error**: Build errors during `pip3 install pygatt`

**Solutions**:
1. Install build dependencies:
   ```bash
   sudo apt install -y python3-dev libglib2.0-dev libboost-python-dev
   ```

2. Try installing without cache:
   ```bash
   pip3 install --no-cache-dir pygatt
   ```

3. Alternative: Use system package if available:
   ```bash
   sudo apt install python3-pygatt
   ```

### Service Won't Start

**Error**: Systemd service fails to start

**Solutions**:
1. Check service status:
   ```bash
   sudo systemctl status bedjet.service
   ```

2. View detailed logs:
   ```bash
   sudo journalctl -u bedjet.service -n 50
   ```

3. Verify paths in bedjet.service are correct
4. Check file permissions:
   ```bash
   ls -l bedjet_mqtt_bridge.py
   chmod +x bedjet_mqtt_bridge.py  # If needed
   ```

### No Data in Home Assistant

**Error**: Entities created but show "Unknown" or "Unavailable"

**Solutions**:
1. Check MQTT bridge is running
2. Verify topics are being published:
   ```bash
   mosquitto_sub -h homeassistant.local -t 'bedjet/#'
   ```
3. Check entity names match device name
4. Verify MQTT integration is working in HA
5. Check HA logs for errors

## Advanced Configuration

### Multiple BedJets

To support multiple BedJets, run multiple instances of the MQTT bridge:

1. Create separate config files:
   ```bash
   cp config.json bedjet1_config.json
   cp config.json bedjet2_config.json
   ```

2. Edit each config with different:
   - `bedjet_mac`
   - `bedjet_name` (or let it auto-detect)

3. Create separate systemd services:
   ```bash
   cp bedjet.service bedjet1.service
   cp bedjet.service bedjet2.service
   ```

4. Update ExecStart in each service file to use the correct config

### Custom MQTT Topics

Edit `bedjet_mqtt_bridge.py` to customize topic structure if needed.

### Temperature Units

Change `use_fahrenheit` in config.json:
- `true` for Fahrenheit (default)
- `false` for Celsius

## Getting Help

If you're still having issues:

1. **Enable verbose logging**:
   ```bash
   python3 bedjet_mqtt_bridge.py -c config.json -v
   ```

2. **Collect diagnostic information**:
   ```bash
   # System info
   uname -a
   python3 --version
   hciconfig

   # Service status
   sudo systemctl status bluetooth
   sudo systemctl status bedjet.service

   # Logs
   sudo journalctl -u bedjet.service -n 100
   ```

3. **Test with diagnostic tool**:
   ```bash
   python3 bedjet_diagnostic.py -m XX:XX:XX:XX:XX:XX -v
   ```

4. **Open a GitHub issue** with:
   - Your system info
   - Error messages
   - Relevant logs
   - Steps to reproduce

## Next Steps

Once everything is working:

1. **Create automations** in Home Assistant
2. **Set up dashboards** with climate cards
3. **Configure biorhythm presets** via BedJet app
4. **Explore advanced features** in the diagnostic tool

Enjoy your automated BedJet! 🎉
