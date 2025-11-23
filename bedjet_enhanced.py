"""
BedJet Enhanced BLE Control Library
====================================

Comprehensive reverse-engineered Bluetooth Low Energy control library for BedJet V2/V3
climate control devices. Based on protocol analysis from ESPHome and community research.

Author: Reverse Engineering Project
Version: 2.0.0
"""

import pygatt
from binascii import hexlify
import paho.mqtt.client as mqtt
import time
import sys
import math
import datetime
from enum import IntEnum
from dataclasses import dataclass
from typing import Optional, Callable, Dict, Any
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# GATT Service and Characteristic UUIDs
# ============================================================================

BEDJET_SERVICE_UUID = "00001000-bed0-0080-aa55-4265644a6574"
BEDJET_STATUS_UUID = "00002000-bed0-0080-aa55-4265644a6574"
BEDJET_NAME_UUID = "00002001-bed0-0080-aa55-4265644a6574"
BEDJET_COMMAND_UUID = "00002004-bed0-0080-aa55-4265644a6574"


# ============================================================================
# Protocol Enumerations
# ============================================================================

class BedjetCommand(IntEnum):
    """Command types for BedJet control"""
    CMD_BUTTON = 0x01
    CMD_SET_RUNTIME = 0x02
    CMD_SET_TEMP = 0x03
    CMD_STATUS = 0x06
    CMD_SET_FAN = 0x07
    CMD_SET_CLOCK = 0x08


class BedjetButton(IntEnum):
    """Button codes for button press simulation"""
    # Mode buttons
    BTN_OFF = 0x01
    BTN_COOL = 0x02
    BTN_HEAT = 0x03
    BTN_TURBO = 0x04
    BTN_DRY = 0x05
    BTN_EXTHT = 0x06

    # Control buttons
    BTN_FAN_UP = 0x10
    BTN_FAN_DOWN = 0x11
    BTN_TEMP_UP = 0x12
    BTN_TEMP_DOWN = 0x13

    # Memory preset buttons (biorhythm programs)
    BTN_M1 = 0x20
    BTN_M2 = 0x21
    BTN_M3 = 0x22

    # Magic/diagnostic commands
    MAGIC_DEBUG_ON = 0x40
    MAGIC_DEBUG_OFF = 0x41
    MAGIC_CONNTEST = 0x42
    MAGIC_UPDATE = 0x43
    MAGIC_NOTIFY_ACK = 0x52


class BedjetMode(IntEnum):
    """Operating modes"""
    MODE_STANDBY = 0x00  # Off
    MODE_HEAT = 0x01     # Heat (4 hour max)
    MODE_TURBO = 0x02    # Turbo heat
    MODE_EXTHT = 0x03    # Extended heat (10 hour max)
    MODE_COOL = 0x04     # Cool/fan only
    MODE_DRY = 0x05      # Dry mode
    MODE_WAIT = 0x06     # Biorhythm wait step


class BedjetPacketFormat(IntEnum):
    """Status packet format identifiers"""
    PACKET_FORMAT_DEBUG = 0x05
    PACKET_FORMAT_V3_HOME = 0x56


class BedjetPacketType(IntEnum):
    """Packet type identifiers"""
    PACKET_TYPE_STATUS = 0x01
    PACKET_TYPE_DEBUG = 0x02


class BedjetNotifyCode(IntEnum):
    """Notification codes"""
    NOTIFY_NONE = 0x00
    NOTIFY_FILTER = 0x01              # Filter maintenance
    NOTIFY_UPDATE = 0x02              # Firmware update available
    NOTIFY_UPDATE_FAIL = 0x03         # Update failed
    NOTIFY_UPDATE_SUCCESS = 0x04      # Update successful
    NOTIFY_BIO_CLOCK_NOT_SET = 0x05   # Biorhythm clock not set
    NOTIFY_BIO_FAIL_PREREQUIRE = 0x06 # Biorhythm prerequisite failed
    NOTIFY_BIO_FAIL_TOO_LONG = 0x07   # Biorhythm program too long


# ============================================================================
# Status Packet Data Structure
# ============================================================================

@dataclass
class BedjetStatusPacket:
    """
    Complete BedJet status packet structure (30-31 bytes)
    All temperature values are in "steps" where 1 step = 0.5°C
    """
    # Packet header (bytes 0-3)
    is_partial: bool
    packet_format: int
    expecting_length: int
    packet_type: int

    # Time remaining (bytes 4-6)
    time_remaining_hrs: int
    time_remaining_mins: int
    time_remaining_secs: int

    # Temperature (bytes 7-8)
    actual_temp_step: int    # Outlet air temperature
    target_temp_step: int    # Target temperature

    # Operating state (bytes 9-10)
    mode: BedjetMode
    fan_step: int           # 0-19 (5% to 100% in 5% increments)

    # Runtime limits (bytes 11-14)
    max_hrs: int
    max_mins: int
    min_temp_step: int
    max_temp_step: int

    # Turbo mode (bytes 15-16)
    turbo_time: int         # Seconds remaining in turbo

    # Environmental (bytes 17-18)
    ambient_temp_step: int  # Room temperature
    shutdown_reason: int

    # Configuration (byte 25)
    dual_zone_flags: int

    # Status (bytes 26-29)
    update_phase: int
    flags_packed: int
    bio_sequence_step: int
    notify_code: BedjetNotifyCode

    # Convenience properties
    @property
    def actual_temp_celsius(self) -> float:
        """Actual outlet temperature in Celsius"""
        return self.actual_temp_step / 2.0

    @property
    def actual_temp_fahrenheit(self) -> float:
        """Actual outlet temperature in Fahrenheit"""
        return (self.actual_temp_step * 0.9) + 32

    @property
    def target_temp_celsius(self) -> float:
        """Target temperature in Celsius"""
        return self.target_temp_step / 2.0

    @property
    def target_temp_fahrenheit(self) -> float:
        """Target temperature in Fahrenheit"""
        return (self.target_temp_step * 0.9) + 32

    @property
    def ambient_temp_celsius(self) -> float:
        """Ambient room temperature in Celsius"""
        return self.ambient_temp_step / 2.0

    @property
    def ambient_temp_fahrenheit(self) -> float:
        """Ambient room temperature in Fahrenheit"""
        return (self.ambient_temp_step * 0.9) + 32

    @property
    def fan_speed_percent(self) -> int:
        """Fan speed as percentage (5-100%)"""
        return 5 + (self.fan_step * 5)

    @property
    def time_remaining_seconds(self) -> int:
        """Total time remaining in seconds"""
        return (self.time_remaining_hrs * 3600 +
                self.time_remaining_mins * 60 +
                self.time_remaining_secs)

    @property
    def mode_name(self) -> str:
        """Human-readable mode name"""
        mode_names = {
            BedjetMode.MODE_STANDBY: "off",
            BedjetMode.MODE_HEAT: "heat",
            BedjetMode.MODE_TURBO: "turbo",
            BedjetMode.MODE_EXTHT: "ext heat",
            BedjetMode.MODE_COOL: "cool",
            BedjetMode.MODE_DRY: "dry",
            BedjetMode.MODE_WAIT: "wait"
        }
        return mode_names.get(self.mode, f"unknown({self.mode})")

    def to_dict(self) -> Dict[str, Any]:
        """Convert status to dictionary for easy serialization"""
        return {
            'mode': self.mode_name,
            'actual_temp_f': round(self.actual_temp_fahrenheit, 1),
            'actual_temp_c': round(self.actual_temp_celsius, 1),
            'target_temp_f': round(self.target_temp_fahrenheit, 1),
            'target_temp_c': round(self.target_temp_celsius, 1),
            'ambient_temp_f': round(self.ambient_temp_fahrenheit, 1),
            'ambient_temp_c': round(self.ambient_temp_celsius, 1),
            'fan_speed_percent': self.fan_speed_percent,
            'time_remaining_hrs': self.time_remaining_hrs,
            'time_remaining_mins': self.time_remaining_mins,
            'time_remaining_secs': self.time_remaining_secs,
            'time_remaining_total_secs': self.time_remaining_seconds,
            'notify_code': self.notify_code,
            'bio_sequence_step': self.bio_sequence_step,
            'is_dual_zone': bool(self.dual_zone_flags)
        }


# ============================================================================
# BedJet Codec - Packet Encoding/Decoding
# ============================================================================

class BedjetCodec:
    """Handles encoding and decoding of BedJet BLE packets"""

    @staticmethod
    def encode_button_command(button: BedjetButton) -> bytes:
        """Encode a button press command"""
        return bytes([BedjetCommand.CMD_BUTTON, button])

    @staticmethod
    def encode_set_temp_celsius(temp_c: float) -> bytes:
        """
        Encode temperature setting command (Celsius)
        Range: ~19°C to 43°C (38-86 steps)
        """
        temp_step = int(temp_c * 2)
        # Clamp to valid range
        temp_step = max(38, min(86, temp_step))
        return bytes([BedjetCommand.CMD_SET_TEMP, temp_step])

    @staticmethod
    def encode_set_temp_fahrenheit(temp_f: float) -> bytes:
        """
        Encode temperature setting command (Fahrenheit)
        Range: 66°F to 109°F
        Uses V2 legacy encoding formula
        """
        temp_f = max(66, min(109, int(temp_f)))
        temp_byte = int((temp_f - 60) / 9) + (temp_f - 66) + 0x26
        return bytes([BedjetCommand.CMD_SET_TEMP, temp_byte])

    @staticmethod
    def encode_set_fan_percent(percent: int) -> bytes:
        """
        Encode fan speed setting (5-100% in 5% increments)
        """
        percent = max(5, min(100, percent))
        # Round to nearest 5%
        percent = round(percent / 5) * 5
        fan_step = int(percent / 5) - 1
        return bytes([BedjetCommand.CMD_SET_FAN, fan_step])

    @staticmethod
    def encode_set_runtime(hours: int, minutes: int) -> bytes:
        """
        Encode runtime setting command
        hours: 0-10, minutes: 0-59
        """
        hours = max(0, min(10, hours))
        minutes = max(0, min(59, minutes))
        return bytes([BedjetCommand.CMD_SET_RUNTIME, hours, minutes])

    @staticmethod
    def encode_set_clock(hours: int, minutes: int) -> bytes:
        """
        Encode clock setting command (24-hour format)
        hours: 0-23, minutes: 0-59
        """
        hours = max(0, min(23, hours))
        minutes = max(0, min(59, minutes))
        return bytes([BedjetCommand.CMD_SET_CLOCK, hours, minutes])

    @staticmethod
    def encode_status_request() -> bytes:
        """Request status update"""
        return bytes([BedjetCommand.CMD_STATUS])

    @staticmethod
    def decode_status_packet(data: bytes) -> Optional[BedjetStatusPacket]:
        """
        Decode status packet from BLE notification
        Returns None if packet is invalid
        """
        if len(data) < 30:
            logger.warning(f"Status packet too short: {len(data)} bytes")
            return None

        # Parse packet header
        is_partial = bool(data[0])
        packet_format = data[1]
        expecting_length = data[2]
        packet_type = data[3]

        # Validate packet type
        if packet_type != BedjetPacketType.PACKET_TYPE_STATUS:
            logger.debug(f"Non-status packet type: {packet_type}")
            return None

        # Parse time remaining
        time_hrs = data[4]
        time_mins = data[5]
        time_secs = data[6]

        # Parse temperatures
        actual_temp = data[7]
        target_temp = data[8]

        # Parse mode and fan
        mode = BedjetMode(data[9]) if data[9] < 7 else BedjetMode.MODE_STANDBY
        fan_step = min(19, data[10])  # Clamp to valid range

        # Parse runtime limits
        max_hrs = data[11]
        max_mins = data[12]
        min_temp = data[13]
        max_temp = data[14]

        # Parse turbo time (2 bytes, little-endian)
        turbo_time = data[15] | (data[16] << 8) if len(data) > 16 else 0

        # Parse environmental
        ambient_temp = data[17] if len(data) > 17 else 0
        shutdown_reason = data[18] if len(data) > 18 else 0

        # Parse configuration and status
        dual_zone = data[25] if len(data) > 25 else 0
        update_phase = data[26] if len(data) > 26 else 0
        flags = data[27] if len(data) > 27 else 0
        bio_step = data[28] if len(data) > 28 else 0
        notify = BedjetNotifyCode(data[29]) if len(data) > 29 else BedjetNotifyCode.NOTIFY_NONE

        # Validate critical fields
        if not (38 <= target_temp <= 86):
            logger.warning(f"Target temp out of range: {target_temp}")
        if not (1 <= actual_temp <= 100):
            logger.warning(f"Actual temp out of range: {actual_temp}")

        return BedjetStatusPacket(
            is_partial=is_partial,
            packet_format=packet_format,
            expecting_length=expecting_length,
            packet_type=packet_type,
            time_remaining_hrs=time_hrs,
            time_remaining_mins=time_mins,
            time_remaining_secs=time_secs,
            actual_temp_step=actual_temp,
            target_temp_step=target_temp,
            mode=mode,
            fan_step=fan_step,
            max_hrs=max_hrs,
            max_mins=max_mins,
            min_temp_step=min_temp,
            max_temp_step=max_temp,
            turbo_time=turbo_time,
            ambient_temp_step=ambient_temp,
            shutdown_reason=shutdown_reason,
            dual_zone_flags=dual_zone,
            update_phase=update_phase,
            flags_packed=flags,
            bio_sequence_step=bio_step,
            notify_code=notify
        )


# ============================================================================
# Enhanced BedJet Device Class
# ============================================================================

class BedjetDevice:
    """
    Enhanced BedJet device controller with full protocol support
    """

    def __init__(self, mac_address: str, status_callback: Optional[Callable] = None):
        """
        Initialize BedJet device

        Args:
            mac_address: Bluetooth MAC address of BedJet device
            status_callback: Optional callback function(status: BedjetStatusPacket)
        """
        self.mac_address = mac_address
        self.status_callback = status_callback
        self.adapter = None
        self.device = None
        self.device_name = None
        self.codec = BedjetCodec()
        self.current_status: Optional[BedjetStatusPacket] = None

    def connect(self, max_retries: int = 4) -> bool:
        """
        Connect to BedJet device

        Args:
            max_retries: Maximum connection retry attempts

        Returns:
            True if connected successfully
        """
        logger.info(f"Connecting to BedJet at {self.mac_address}")

        # Initialize adapter
        self.adapter = pygatt.backends.GATTToolBackend()

        try:
            self.adapter.stop()
        except:
            pass

        self.adapter.start()

        # Attempt connection with retries
        for attempt in range(max_retries):
            try:
                self.device = self.adapter.connect(self.mac_address)
                logger.info(f"Connected successfully on attempt {attempt + 1}")

                # Read device name
                try:
                    name_bytes = self.device.char_read(BEDJET_NAME_UUID)
                    self.device_name = name_bytes.decode('utf-8')
                    logger.info(f"Device name: {self.device_name}")
                except Exception as e:
                    logger.warning(f"Could not read device name: {e}")
                    self.device_name = "BEDJET-Unknown"

                # Subscribe to status notifications
                self.device.subscribe(BEDJET_STATUS_UUID, callback=self._handle_status)
                logger.info("Subscribed to status notifications")

                # Request initial status
                self.request_status()

                return True

            except pygatt.exceptions.NotConnectedError:
                logger.warning(f"Connection attempt {attempt + 1}/{max_retries} failed")
                time.sleep(1)

        logger.error(f"Failed to connect after {max_retries} attempts")
        return False

    def disconnect(self):
        """Disconnect from device and clean up"""
        if self.adapter:
            try:
                self.adapter.stop()
                logger.info("Disconnected from BedJet")
            except Exception as e:
                logger.error(f"Error disconnecting: {e}")

    def _handle_status(self, handle: int, data: bytes):
        """Internal callback for status notifications"""
        try:
            logger.debug(f"Received {len(data)} bytes: {hexlify(data).decode()}")

            status = self.codec.decode_status_packet(data)
            if status:
                self.current_status = status
                logger.debug(f"Status: {status.to_dict()}")

                # Call user callback if provided
                if self.status_callback:
                    self.status_callback(status)
            else:
                logger.warning("Failed to decode status packet")

        except Exception as e:
            logger.error(f"Error handling status: {e}")

    def _write_command(self, command: bytes):
        """Write command to BedJet"""
        try:
            logger.debug(f"Sending command: {hexlify(command).decode()}")
            self.device.char_write(BEDJET_COMMAND_UUID, list(command))
        except Exception as e:
            logger.error(f"Error writing command: {e}")
            raise

    # ========================================================================
    # High-level Control Methods
    # ========================================================================

    def set_mode(self, mode: str):
        """
        Set operating mode

        Args:
            mode: 'off', 'cool', 'heat', 'turbo', 'dry', 'ext_heat'
        """
        mode_map = {
            'off': BedjetButton.BTN_OFF,
            'cool': BedjetButton.BTN_COOL,
            'heat': BedjetButton.BTN_HEAT,
            'turbo': BedjetButton.BTN_TURBO,
            'dry': BedjetButton.BTN_DRY,
            'ext_heat': BedjetButton.BTN_EXTHT,
            'ext_ht': BedjetButton.BTN_EXTHT,
        }

        if mode not in mode_map:
            raise ValueError(f"Invalid mode: {mode}. Valid modes: {list(mode_map.keys())}")

        command = self.codec.encode_button_command(mode_map[mode])
        self._write_command(command)
        logger.info(f"Set mode to: {mode}")

    def set_temp_fahrenheit(self, temp_f: float):
        """Set target temperature in Fahrenheit (66-109°F)"""
        command = self.codec.encode_set_temp_fahrenheit(temp_f)
        self._write_command(command)
        logger.info(f"Set temperature to: {temp_f}°F")

    def set_temp_celsius(self, temp_c: float):
        """Set target temperature in Celsius (19-43°C)"""
        command = self.codec.encode_set_temp_celsius(temp_c)
        self._write_command(command)
        logger.info(f"Set temperature to: {temp_c}°C")

    def set_fan_speed(self, percent: int):
        """Set fan speed (5-100% in 5% increments)"""
        command = self.codec.encode_set_fan_percent(percent)
        self._write_command(command)
        logger.info(f"Set fan speed to: {percent}%")

    def set_runtime(self, hours: int, minutes: int = 0):
        """Set runtime duration"""
        command = self.codec.encode_set_runtime(hours, minutes)
        self._write_command(command)
        logger.info(f"Set runtime to: {hours}h {minutes}m")

    def set_clock(self, hours: int, minutes: int):
        """Set device clock (24-hour format)"""
        command = self.codec.encode_set_clock(hours, minutes)
        self._write_command(command)
        logger.info(f"Set clock to: {hours:02d}:{minutes:02d}")

    def press_button(self, button: BedjetButton):
        """Press a specific button"""
        command = self.codec.encode_button_command(button)
        self._write_command(command)
        logger.info(f"Pressed button: {button.name}")

    def request_status(self):
        """Request status update from device"""
        command = self.codec.encode_status_request()
        self._write_command(command)
        logger.debug("Requested status update")

    # Convenience methods for button controls
    def fan_up(self):
        """Increase fan speed"""
        self.press_button(BedjetButton.BTN_FAN_UP)

    def fan_down(self):
        """Decrease fan speed"""
        self.press_button(BedjetButton.BTN_FAN_DOWN)

    def temp_up(self):
        """Increase temperature"""
        self.press_button(BedjetButton.BTN_TEMP_UP)

    def temp_down(self):
        """Decrease temperature"""
        self.press_button(BedjetButton.BTN_TEMP_DOWN)

    def activate_preset(self, preset: int):
        """
        Activate biorhythm memory preset

        Args:
            preset: 1, 2, or 3
        """
        preset_map = {
            1: BedjetButton.BTN_M1,
            2: BedjetButton.BTN_M2,
            3: BedjetButton.BTN_M3
        }

        if preset not in preset_map:
            raise ValueError(f"Invalid preset: {preset}. Must be 1, 2, or 3")

        self.press_button(preset_map[preset])
        logger.info(f"Activated preset M{preset}")

    def acknowledge_notification(self):
        """Acknowledge pending notification"""
        self.press_button(BedjetButton.MAGIC_NOTIFY_ACK)
        logger.info("Acknowledged notification")


# ============================================================================
# Main execution for testing
# ============================================================================

if __name__ == "__main__":
    print("BedJet Enhanced Library - Test Mode")
    print("=" * 60)
    print()
    print("This is the enhanced BedJet library with full protocol support.")
    print("Use bedjet_mqtt_bridge.py to run the MQTT bridge for Home Assistant.")
    print()
    print("Example usage:")
    print()
    print("  from bedjet_enhanced import BedjetDevice")
    print()
    print("  def status_callback(status):")
    print("      print(f'Mode: {status.mode_name}, Temp: {status.actual_temp_fahrenheit}°F')")
    print()
    print("  bedjet = BedjetDevice('XX:XX:XX:XX:XX:XX', status_callback)")
    print("  bedjet.connect()")
    print("  bedjet.set_mode('heat')")
    print("  bedjet.set_temp_fahrenheit(72)")
    print("  bedjet.set_fan_speed(50)")
    print()
