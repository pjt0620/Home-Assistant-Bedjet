#!/usr/bin/env python3
"""
BedJet Diagnostic and Testing Tool
===================================

Interactive tool for testing BedJet commands, monitoring status,
and reverse engineering additional protocol features.

Usage:
    python bedjet_diagnostic.py -m XX:XX:XX:XX:XX:XX
"""

import sys
import argparse
import time
import json
from binascii import hexlify
from bedjet_enhanced import (
    BedjetDevice, BedjetStatusPacket, BedjetButton,
    logger, BedjetCommand
)
import logging


class BedjetDiagnostic:
    """Interactive diagnostic tool for BedJet"""

    def __init__(self, mac_address: str):
        self.mac_address = mac_address
        self.bedjet: BedjetDevice = None
        self.running = False
        self.last_status: BedjetStatusPacket = None
        self.status_log = []

    def connect(self):
        """Connect to BedJet device"""
        print("\n" + "=" * 70)
        print("BedJet Diagnostic Tool v2.0")
        print("=" * 70)
        print(f"Connecting to BedJet at {self.mac_address}...")

        self.bedjet = BedjetDevice(
            mac_address=self.mac_address,
            status_callback=self._on_status
        )

        if not self.bedjet.connect():
            print("ERROR: Failed to connect to BedJet")
            sys.exit(1)

        print(f"✓ Connected to: {self.bedjet.device_name}")
        print("=" * 70)

    def _on_status(self, status: BedjetStatusPacket):
        """Status update callback"""
        self.last_status = status
        self.status_log.append({
            'timestamp': time.time(),
            'status': status.to_dict()
        })

        # Keep only last 100 status updates
        if len(self.status_log) > 100:
            self.status_log = self.status_log[-100:]

    def show_menu(self):
        """Display main menu"""
        print("\n" + "-" * 70)
        print("MAIN MENU")
        print("-" * 70)
        print("Status & Monitoring:")
        print("  1. Show current status")
        print("  2. Show raw status packet")
        print("  3. Monitor status (real-time)")
        print("  4. Show status history")
        print()
        print("Mode Control:")
        print("  10. Turn OFF")
        print("  11. Set COOL mode")
        print("  12. Set HEAT mode")
        print("  13. Set TURBO mode")
        print("  14. Set DRY mode")
        print("  15. Set EXTENDED HEAT mode")
        print()
        print("Temperature Control:")
        print("  20. Set temperature (Fahrenheit)")
        print("  21. Set temperature (Celsius)")
        print("  22. Temp UP")
        print("  23. Temp DOWN")
        print()
        print("Fan Control:")
        print("  30. Set fan speed (%)")
        print("  31. Fan UP")
        print("  32. Fan DOWN")
        print()
        print("Runtime Control:")
        print("  40. Set runtime (hours:minutes)")
        print("  41. Set clock time")
        print()
        print("Biorhythm Presets:")
        print("  50. Activate M1")
        print("  51. Activate M2")
        print("  52. Activate M3")
        print()
        print("Advanced/Testing:")
        print("  60. Send raw button command (hex)")
        print("  61. Request status update")
        print("  62. Acknowledge notification")
        print("  63. Connection test")
        print("  64. Export status log")
        print()
        print("Other:")
        print("  0. Quit")
        print("-" * 70)

    def run_interactive(self):
        """Run interactive menu loop"""
        self.running = True

        while self.running:
            self.show_menu()

            try:
                choice = input("\nEnter choice: ").strip()

                if choice == '0':
                    self.running = False
                    break

                self.handle_choice(choice)

            except KeyboardInterrupt:
                print("\n\nInterrupted by user")
                self.running = False
                break
            except Exception as e:
                print(f"\nERROR: {e}")
                logger.exception("Error in interactive loop")

        print("\nExiting...")

    def handle_choice(self, choice: str):
        """Handle menu choice"""
        # Status & Monitoring
        if choice == '1':
            self.show_current_status()
        elif choice == '2':
            self.show_raw_status()
        elif choice == '3':
            self.monitor_status()
        elif choice == '4':
            self.show_status_history()

        # Mode Control
        elif choice == '10':
            self.bedjet.set_mode('off')
            print("✓ Set mode to OFF")
        elif choice == '11':
            self.bedjet.set_mode('cool')
            print("✓ Set mode to COOL")
        elif choice == '12':
            self.bedjet.set_mode('heat')
            print("✓ Set mode to HEAT")
        elif choice == '13':
            self.bedjet.set_mode('turbo')
            print("✓ Set mode to TURBO")
        elif choice == '14':
            self.bedjet.set_mode('dry')
            print("✓ Set mode to DRY")
        elif choice == '15':
            self.bedjet.set_mode('ext_heat')
            print("✓ Set mode to EXTENDED HEAT")

        # Temperature Control
        elif choice == '20':
            temp = float(input("Enter temperature (°F, 66-109): "))
            self.bedjet.set_temp_fahrenheit(temp)
            print(f"✓ Set temperature to {temp}°F")
        elif choice == '21':
            temp = float(input("Enter temperature (°C, 19-43): "))
            self.bedjet.set_temp_celsius(temp)
            print(f"✓ Set temperature to {temp}°C")
        elif choice == '22':
            self.bedjet.temp_up()
            print("✓ Temp UP")
        elif choice == '23':
            self.bedjet.temp_down()
            print("✓ Temp DOWN")

        # Fan Control
        elif choice == '30':
            percent = int(input("Enter fan speed (5-100%, multiples of 5): "))
            self.bedjet.set_fan_speed(percent)
            print(f"✓ Set fan speed to {percent}%")
        elif choice == '31':
            self.bedjet.fan_up()
            print("✓ Fan UP")
        elif choice == '32':
            self.bedjet.fan_down()
            print("✓ Fan DOWN")

        # Runtime Control
        elif choice == '40':
            runtime = input("Enter runtime (HH:MM or minutes): ").strip()
            if ':' in runtime:
                hours, mins = runtime.split(':')
                self.bedjet.set_runtime(int(hours), int(mins))
                print(f"✓ Set runtime to {hours}h {mins}m")
            else:
                minutes = int(runtime)
                self.bedjet.set_runtime(minutes // 60, minutes % 60)
                print(f"✓ Set runtime to {minutes} minutes")
        elif choice == '41':
            clock_time = input("Enter time (HH:MM, 24-hour): ").strip()
            hours, mins = clock_time.split(':')
            self.bedjet.set_clock(int(hours), int(mins))
            print(f"✓ Set clock to {hours}:{mins}")

        # Biorhythm Presets
        elif choice == '50':
            self.bedjet.activate_preset(1)
            print("✓ Activated preset M1")
        elif choice == '51':
            self.bedjet.activate_preset(2)
            print("✓ Activated preset M2")
        elif choice == '52':
            self.bedjet.activate_preset(3)
            print("✓ Activated preset M3")

        # Advanced
        elif choice == '60':
            button_hex = input("Enter button code (hex, e.g., 0x01): ").strip()
            button_code = int(button_hex, 16)
            self.bedjet.press_button(BedjetButton(button_code))
            print(f"✓ Sent button command: {button_hex}")
        elif choice == '61':
            self.bedjet.request_status()
            print("✓ Requested status update")
        elif choice == '62':
            self.bedjet.acknowledge_notification()
            print("✓ Acknowledged notification")
        elif choice == '63':
            self.bedjet.press_button(BedjetButton.MAGIC_CONNTEST)
            print("✓ Sent connection test command")
        elif choice == '64':
            self.export_status_log()

        else:
            print(f"Unknown choice: {choice}")

    def show_current_status(self):
        """Display current status in formatted output"""
        if not self.last_status:
            print("\nNo status received yet. Requesting...")
            self.bedjet.request_status()
            time.sleep(1)

        if not self.last_status:
            print("ERROR: No status available")
            return

        s = self.last_status
        print("\n" + "=" * 70)
        print("CURRENT STATUS")
        print("=" * 70)
        print(f"Mode:              {s.mode_name.upper()}")
        print(f"Actual Temp:       {s.actual_temp_fahrenheit:.1f}°F ({s.actual_temp_celsius:.1f}°C)")
        print(f"Target Temp:       {s.target_temp_fahrenheit:.1f}°F ({s.target_temp_celsius:.1f}°C)")
        print(f"Ambient Temp:      {s.ambient_temp_fahrenheit:.1f}°F ({s.ambient_temp_celsius:.1f}°C)")
        print(f"Fan Speed:         {s.fan_speed_percent}%")
        print(f"Time Remaining:    {s.time_remaining_hrs}h {s.time_remaining_mins}m {s.time_remaining_secs}s")
        print(f"Bio Sequence Step: {s.bio_sequence_step}")
        print(f"Notification:      {s.notify_code} ({s.notify_code.name})")
        print(f"Dual Zone:         {'Yes' if s.dual_zone_flags else 'No'}")
        print("=" * 70)

    def show_raw_status(self):
        """Display raw status packet data"""
        if not self.last_status:
            print("\nNo status received yet")
            return

        print("\n" + "=" * 70)
        print("RAW STATUS PACKET")
        print("=" * 70)
        print(json.dumps(self.last_status.to_dict(), indent=2))
        print("=" * 70)

    def monitor_status(self):
        """Real-time status monitoring"""
        print("\n" + "=" * 70)
        print("REAL-TIME STATUS MONITOR (Press Ctrl+C to stop)")
        print("=" * 70)

        try:
            while True:
                if self.last_status:
                    s = self.last_status
                    output = (
                        f"\rMode: {s.mode_name:10s} | "
                        f"Temp: {s.actual_temp_fahrenheit:5.1f}°F → {s.target_temp_fahrenheit:5.1f}°F | "
                        f"Fan: {s.fan_speed_percent:3d}% | "
                        f"Time: {s.time_remaining_hrs}:{s.time_remaining_mins:02d}:{s.time_remaining_secs:02d}"
                    )
                    print(output, end='', flush=True)

                time.sleep(0.5)

        except KeyboardInterrupt:
            print("\n\nStopped monitoring")

    def show_status_history(self):
        """Show recent status history"""
        if not self.status_log:
            print("\nNo status history available")
            return

        print("\n" + "=" * 70)
        print(f"STATUS HISTORY (Last {len(self.status_log)} updates)")
        print("=" * 70)

        for i, entry in enumerate(self.status_log[-20:]):  # Show last 20
            ts = time.strftime('%H:%M:%S', time.localtime(entry['timestamp']))
            status = entry['status']
            print(f"{i+1:3d}. [{ts}] Mode: {status['mode']:10s} "
                  f"Temp: {status['actual_temp_f']:5.1f}°F "
                  f"Fan: {status['fan_speed_percent']:3d}%")

        print("=" * 70)

    def export_status_log(self):
        """Export status log to JSON file"""
        filename = f"bedjet_status_log_{int(time.time())}.json"

        try:
            with open(filename, 'w') as f:
                json.dump(self.status_log, f, indent=2)

            print(f"\n✓ Exported {len(self.status_log)} status updates to {filename}")

        except Exception as e:
            print(f"\nERROR: Failed to export log: {e}")

    def disconnect(self):
        """Disconnect from device"""
        if self.bedjet:
            self.bedjet.disconnect()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="BedJet Diagnostic and Testing Tool"
    )
    parser.add_argument(
        '-m', '--mac',
        required=True,
        help='BedJet MAC address (XX:XX:XX:XX:XX:XX)'
    )
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )

    args = parser.parse_args()

    # Set up logging
    log_level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Create diagnostic tool
    diag = BedjetDiagnostic(args.mac)

    try:
        diag.connect()
        time.sleep(2)  # Wait for initial status
        diag.run_interactive()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    except Exception as e:
        print(f"\nERROR: {e}")
        logger.exception("Fatal error")
    finally:
        diag.disconnect()


if __name__ == "__main__":
    main()
