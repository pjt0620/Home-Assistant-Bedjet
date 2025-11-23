#!/usr/bin/env python3
"""
BedJet V2 Compatibility Adapter
================================

This module provides V2-specific overrides for the enhanced library.
Use this if you're having issues with V2 compatibility.

Usage:
    from bedjet_v2_adapter import BedjetV2Device

    # Instead of BedjetDevice, use BedjetV2Device
    bedjet = BedjetV2Device('XX:XX:XX:XX:XX:XX')
    bedjet.connect()
"""

from bedjet_enhanced import (
    BedjetDevice, BedjetCodec, BedjetStatusPacket, BedjetMode,
    BedjetCommand, logger, BedjetNotifyCode
)
from typing import Optional
import logging


class BedjetV2Codec(BedjetCodec):
    """V2-specific codec with legacy temperature handling"""

    @staticmethod
    def encode_set_temp_fahrenheit(temp_f: float) -> bytes:
        """
        V2 Legacy temperature encoding
        This is the original formula from the V2 implementation
        """
        temp_f = max(66, min(109, int(temp_f)))
        temp_byte = int((temp_f - 60) / 9) + (temp_f - 66) + 0x26
        logger.debug(f"V2 temp encoding: {temp_f}°F -> byte 0x{temp_byte:02X}")
        return bytes([BedjetCommand.CMD_SET_TEMP, temp_byte])

    @staticmethod
    def decode_status_packet(data: bytes) -> Optional[BedjetStatusPacket]:
        """
        V2-specific status packet decoder
        Tries V2 legacy mode detection if needed
        """
        if len(data) < 30:
            logger.warning(f"V2: Status packet too short: {len(data)} bytes")
            return None

        # Parse packet header
        is_partial = bool(data[0])
        packet_format = data[1]
        expecting_length = data[2]
        packet_type = data[3]

        logger.debug(f"V2: packet_format=0x{packet_format:02X}, type=0x{packet_type:02X}")

        # V2 might use different packet format (not 0x56)
        if packet_format not in [0x05, 0x56]:
            logger.warning(f"V2: Unknown packet_format: 0x{packet_format:02X}")

        # Validate packet type
        if packet_type != 0x01:  # STATUS
            logger.debug(f"V2: Non-status packet type: {packet_type}")
            return None

        # Parse time remaining
        time_hrs = data[4]
        time_mins = data[5]
        time_secs = data[6]

        # Parse temperatures - V2 uses same structure
        actual_temp = data[7]
        target_temp = data[8]

        # Parse mode - try byte 9 first, then legacy method
        mode_byte = data[9]

        # Try standard mode detection
        if mode_byte < 7:
            mode = BedjetMode(mode_byte)
            logger.debug(f"V2: Mode from byte 9: {mode}")
        else:
            # Fall back to V2 legacy mode detection using bytes 13-14
            logger.debug("V2: Using legacy mode detection (bytes 13-14)")
            mode = BedjetMode.MODE_STANDBY  # Default

            if data[14] == 0x50 and data[13] == 0x14:
                mode = BedjetMode.MODE_STANDBY
            elif data[14] == 0x34:
                mode = BedjetMode.MODE_COOL
            elif data[14] == 0x56:
                mode = BedjetMode.MODE_TURBO
            elif data[14] == 0x50 and data[13] == 0x2D:
                mode = BedjetMode.MODE_HEAT
            elif data[14] == 0x3E:
                mode = BedjetMode.MODE_DRY
            elif data[14] == 0x43:
                mode = BedjetMode.MODE_EXTHT

            logger.debug(f"V2: Legacy mode detection: {mode} (from [13]=0x{data[13]:02X}, [14]=0x{data[14]:02X})")

        # Parse fan
        fan_step = min(19, data[10])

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

        # Parse configuration and status (V2 might not have all these)
        dual_zone = data[25] if len(data) > 25 else 0
        update_phase = data[26] if len(data) > 26 else 0
        flags = data[27] if len(data) > 27 else 0
        bio_step = data[28] if len(data) > 28 else 0
        notify = BedjetNotifyCode(data[29]) if len(data) > 29 else BedjetNotifyCode.NOTIFY_NONE

        # Temperature validation - V2 might have different ranges
        if not (30 <= target_temp <= 90):
            logger.warning(f"V2: Target temp unusual: {target_temp} (step)")
        if not (1 <= actual_temp <= 100):
            logger.warning(f"V2: Actual temp unusual: {actual_temp} (step)")

        status = BedjetStatusPacket(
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

        logger.debug(f"V2: Decoded status - Mode: {status.mode_name}, Temp: {status.actual_temp_fahrenheit:.1f}°F, Fan: {status.fan_speed_percent}%")

        return status


class BedjetV2Device(BedjetDevice):
    """
    BedJet V2-specific device implementation
    Uses V2 codec with legacy temperature and mode handling
    """

    def __init__(self, mac_address: str, status_callback=None):
        super().__init__(mac_address, status_callback)
        # Override codec with V2 version
        self.codec = BedjetV2Codec()
        logger.info("Using BedJet V2 compatibility mode")

    def set_temp_fahrenheit(self, temp_f: float):
        """
        V2-specific temperature setting
        Always uses V2 legacy formula
        """
        command = self.codec.encode_set_temp_fahrenheit(temp_f)
        self._write_command(command)
        logger.info(f"V2: Set temperature to {temp_f}°F (legacy formula)")


# Convenience function for testing
def test_v2_connection(mac_address: str):
    """
    Quick V2 connection test

    Usage:
        python3 -c "from bedjet_v2_adapter import test_v2_connection; test_v2_connection('XX:XX:XX:XX:XX:XX')"
    """
    import time

    logging.basicConfig(level=logging.DEBUG)

    print("\n" + "="*70)
    print("BedJet V2 Connection Test")
    print("="*70)

    def status_callback(status):
        print(f"\n📊 Status Update:")
        print(f"  Mode: {status.mode_name}")
        print(f"  Actual Temp: {status.actual_temp_fahrenheit:.1f}°F ({status.actual_temp_celsius:.1f}°C)")
        print(f"  Target Temp: {status.target_temp_fahrenheit:.1f}°F ({status.target_temp_celsius:.1f}°C)")
        print(f"  Fan Speed: {status.fan_speed_percent}%")
        print(f"  Packet Format: 0x{status.packet_format:02X}")
        print(f"  Time Remaining: {status.time_remaining_hrs}h {status.time_remaining_mins}m")

    print("\n1. Creating V2 device instance...")
    bedjet = BedjetV2Device(mac_address, status_callback)

    print("2. Connecting...")
    if not bedjet.connect():
        print("❌ Connection failed!")
        return False

    print(f"✅ Connected to: {bedjet.device_name}")

    print("\n3. Waiting for status...")
    time.sleep(2)

    if bedjet.current_status:
        print(f"\n✅ V2 device is working!")
        print(f"   packet_format = 0x{bedjet.current_status.packet_format:02X}")
        print(f"   Use this value for V2 documentation")
    else:
        print("⚠️ No status received yet, wait a moment...")

    print("\n4. Testing mode change to COOL...")
    try:
        bedjet.set_mode('cool')
        time.sleep(2)
        print("✅ Mode command sent")
    except Exception as e:
        print(f"❌ Mode command failed: {e}")

    print("\n5. Testing temperature set to 72°F...")
    try:
        bedjet.set_temp_fahrenheit(72)
        time.sleep(2)
        print("✅ Temperature command sent")
    except Exception as e:
        print(f"❌ Temperature command failed: {e}")

    print("\n" + "="*70)
    print("V2 Test Complete!")
    print("="*70)
    print("\nIf everything worked:")
    print("  - Use BedjetV2Device instead of BedjetDevice")
    print("  - Report packet_format value in V2_TESTING.md")
    print("\nIf temperature is wrong:")
    print("  - V2 legacy formula may need adjustment")
    print("  - Report actual vs expected temps")
    print("\nLeave this running to monitor status updates (Ctrl+C to exit)")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n\nDisconnecting...")
        bedjet.disconnect()
        print("Done!")

    return True


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python3 bedjet_v2_adapter.py XX:XX:XX:XX:XX:XX")
        print("\nThis will test V2 compatibility and show packet details")
        sys.exit(1)

    test_v2_connection(sys.argv[1])
