#!/usr/bin/env python3
"""
BedJet MQTT Bridge for Home Assistant
======================================

Enhanced MQTT bridge using the comprehensive BedJet protocol implementation.
Provides full status monitoring and control via MQTT topics.

Configuration via environment variables or config file.
"""

import sys
import time
import json
import argparse
import signal
from typing import Optional
import paho.mqtt.client as mqtt
from bedjet_enhanced import BedjetDevice, BedjetStatusPacket, logger
import logging


# ============================================================================
# Configuration
# ============================================================================

class Config:
    """Configuration holder"""
    def __init__(self):
        # MQTT settings
        self.mqtt_broker = "homeassistant.local"
        self.mqtt_port = 1883
        self.mqtt_user = "homeassistant"
        self.mqtt_password = ""
        self.mqtt_topic_prefix = "bedjet"

        # BedJet settings
        self.bedjet_mac = ""
        self.bedjet_name = "BEDJET"

        # Options
        self.log_level = "INFO"
        self.reconnect_delay = 5
        self.use_fahrenheit = True

    def load_from_file(self, filename: str):
        """Load configuration from JSON file"""
        try:
            with open(filename, 'r') as f:
                config_data = json.load(f)

            # Update attributes from config file
            for key, value in config_data.items():
                if hasattr(self, key):
                    setattr(self, key, value)

            logger.info(f"Loaded configuration from {filename}")
        except Exception as e:
            logger.error(f"Failed to load config file: {e}")
            sys.exit(1)


# ============================================================================
# MQTT Bridge
# ============================================================================

class BedjetMqttBridge:
    """Manages BedJet to MQTT bridge"""

    def __init__(self, config: Config):
        self.config = config
        self.bedjet: Optional[BedjetDevice] = None
        self.mqtt_client: Optional[mqtt.Client] = None
        self.running = False
        self.device_name = config.bedjet_name

    def setup_mqtt(self):
        """Initialize MQTT client"""
        logger.info("Setting up MQTT connection")

        self.mqtt_client = mqtt.Client()
        self.mqtt_client.username_pw_set(
            username=self.config.mqtt_user,
            password=self.config.mqtt_password
        )
        self.mqtt_client.on_connect = self._on_mqtt_connect
        self.mqtt_client.on_message = self._on_mqtt_message

        try:
            self.mqtt_client.connect(
                self.config.mqtt_broker,
                self.config.mqtt_port,
                60
            )
            logger.info(f"Connected to MQTT broker at {self.config.mqtt_broker}")
        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")
            sys.exit(1)

    def setup_bedjet(self):
        """Initialize BedJet device"""
        logger.info("Setting up BedJet connection")

        self.bedjet = BedjetDevice(
            mac_address=self.config.bedjet_mac,
            status_callback=self._on_bedjet_status
        )

        if not self.bedjet.connect():
            logger.error("Failed to connect to BedJet")
            sys.exit(1)

        # Update device name from BedJet
        if self.bedjet.device_name:
            self.device_name = self.bedjet.device_name
            logger.info(f"Using device name: {self.device_name}")

    def _on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT connection callback"""
        logger.info(f"MQTT connected with result code {rc}")

        # Subscribe to command topics
        base_topic = f"{self.config.mqtt_topic_prefix}/{self.device_name}"

        topics = [
            f"{base_topic}/set_mode",
            f"{base_topic}/set_temp",
            f"{base_topic}/set_temp_c",
            f"{base_topic}/set_fan",
            f"{base_topic}/set_runtime",
            f"{base_topic}/control",
            f"{base_topic}/preset",
            f"{base_topic}/command"
        ]

        for topic in topics:
            client.subscribe(topic)
            logger.debug(f"Subscribed to {topic}")

    def _on_mqtt_message(self, client, userdata, message):
        """MQTT message callback"""
        try:
            topic = message.topic
            payload = message.payload.decode('utf-8')
            logger.info(f"MQTT message: {topic} = {payload}")

            # Extract command from topic
            base_topic = f"{self.config.mqtt_topic_prefix}/{self.device_name}"
            command = topic.replace(f"{base_topic}/", "")

            # Handle commands
            self._handle_command(command, payload)

        except Exception as e:
            logger.error(f"Error handling MQTT message: {e}")

    def _handle_command(self, command: str, payload: str):
        """Handle incoming MQTT command"""
        if not self.bedjet:
            logger.error("BedJet not connected")
            return

        try:
            if command == "set_mode":
                self.bedjet.set_mode(payload)

            elif command == "set_temp":
                # Default to Fahrenheit
                temp = float(payload)
                if self.config.use_fahrenheit:
                    self.bedjet.set_temp_fahrenheit(temp)
                else:
                    self.bedjet.set_temp_celsius(temp)

            elif command == "set_temp_c":
                # Explicit Celsius
                self.bedjet.set_temp_celsius(float(payload))

            elif command == "set_fan":
                self.bedjet.set_fan_speed(int(payload))

            elif command == "set_runtime":
                # Payload can be "HH:MM" or minutes as integer
                if ':' in payload:
                    hours, mins = payload.split(':')
                    self.bedjet.set_runtime(int(hours), int(mins))
                else:
                    minutes = int(payload)
                    self.bedjet.set_runtime(minutes // 60, minutes % 60)

            elif command == "control":
                # Button controls: fan_up, fan_down, temp_up, temp_down
                if payload == "fan_up":
                    self.bedjet.fan_up()
                elif payload == "fan_down":
                    self.bedjet.fan_down()
                elif payload == "temp_up":
                    self.bedjet.temp_up()
                elif payload == "temp_down":
                    self.bedjet.temp_down()
                else:
                    logger.warning(f"Unknown control: {payload}")

            elif command == "preset":
                # Biorhythm presets: m1, m2, m3
                preset_map = {'m1': 1, 'm2': 2, 'm3': 3}
                if payload in preset_map:
                    self.bedjet.activate_preset(preset_map[payload])
                else:
                    logger.warning(f"Unknown preset: {payload}")

            elif command == "command":
                # Raw commands for advanced users
                if payload == "status":
                    self.bedjet.request_status()
                elif payload == "ack_notification":
                    self.bedjet.acknowledge_notification()
                else:
                    logger.warning(f"Unknown command: {payload}")

            else:
                logger.warning(f"Unknown command topic: {command}")

        except Exception as e:
            logger.error(f"Error executing command: {e}")

    def _on_bedjet_status(self, status: BedjetStatusPacket):
        """BedJet status update callback"""
        if not self.mqtt_client:
            return

        base_topic = f"{self.config.mqtt_topic_prefix}/{self.device_name}"

        # Publish all status fields
        status_dict = status.to_dict()

        # Individual topics for each sensor
        self.mqtt_client.publish(f"{base_topic}/mode", status_dict['mode'], retain=True)

        # Temperature sensors
        if self.config.use_fahrenheit:
            self.mqtt_client.publish(f"{base_topic}/actual_temp", status_dict['actual_temp_f'], retain=True)
            self.mqtt_client.publish(f"{base_topic}/target_temp", status_dict['target_temp_f'], retain=True)
            self.mqtt_client.publish(f"{base_topic}/ambient_temp", status_dict['ambient_temp_f'], retain=True)
        else:
            self.mqtt_client.publish(f"{base_topic}/actual_temp", status_dict['actual_temp_c'], retain=True)
            self.mqtt_client.publish(f"{base_topic}/target_temp", status_dict['target_temp_c'], retain=True)
            self.mqtt_client.publish(f"{base_topic}/ambient_temp", status_dict['ambient_temp_c'], retain=True)

        # Fan speed
        self.mqtt_client.publish(f"{base_topic}/fan_speed", status_dict['fan_speed_percent'], retain=True)

        # Time remaining
        self.mqtt_client.publish(f"{base_topic}/time_remaining_hrs", status_dict['time_remaining_hrs'], retain=True)
        self.mqtt_client.publish(f"{base_topic}/time_remaining_mins", status_dict['time_remaining_mins'], retain=True)
        self.mqtt_client.publish(f"{base_topic}/time_remaining_secs", status_dict['time_remaining_secs'], retain=True)
        self.mqtt_client.publish(f"{base_topic}/time_remaining_total", status_dict['time_remaining_total_secs'], retain=True)

        # Time remaining formatted string
        time_str = f"{status.time_remaining_hrs}:{status.time_remaining_mins:02d}:{status.time_remaining_secs:02d}"
        self.mqtt_client.publish(f"{base_topic}/time_remaining_string", time_str, retain=True)

        # Additional status
        self.mqtt_client.publish(f"{base_topic}/notify_code", status_dict['notify_code'], retain=True)
        self.mqtt_client.publish(f"{base_topic}/bio_sequence_step", status_dict['bio_sequence_step'], retain=True)
        self.mqtt_client.publish(f"{base_topic}/is_dual_zone", status_dict['is_dual_zone'], retain=True)

        # Complete status as JSON
        self.mqtt_client.publish(f"{base_topic}/status_json", json.dumps(status_dict), retain=True)

        # Availability
        self.mqtt_client.publish(f"{base_topic}/availability", "online", retain=True)

    def run(self):
        """Main run loop"""
        logger.info("Starting BedJet MQTT Bridge")
        self.running = True

        # Set up signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        try:
            # Start MQTT loop
            self.mqtt_client.loop_start()

            # Main loop - just keep running
            while self.running:
                time.sleep(1)

        except Exception as e:
            logger.error(f"Error in main loop: {e}")

        finally:
            self.shutdown()

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, shutting down...")
        self.running = False

    def shutdown(self):
        """Clean shutdown"""
        logger.info("Shutting down BedJet MQTT Bridge")

        # Publish offline status
        if self.mqtt_client:
            base_topic = f"{self.config.mqtt_topic_prefix}/{self.device_name}"
            self.mqtt_client.publish(f"{base_topic}/availability", "offline", retain=True)
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()

        # Disconnect BedJet
        if self.bedjet:
            self.bedjet.disconnect()

        logger.info("Shutdown complete")


# ============================================================================
# Main Entry Point
# ============================================================================

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="BedJet MQTT Bridge for Home Assistant"
    )
    parser.add_argument(
        '-c', '--config',
        help='Configuration file (JSON)',
        default='config.json'
    )
    parser.add_argument(
        '-m', '--mac',
        help='BedJet MAC address (overrides config file)'
    )
    parser.add_argument(
        '-b', '--broker',
        help='MQTT broker address (overrides config file)'
    )
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )

    args = parser.parse_args()

    # Set up logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Load configuration
    config = Config()

    # Try to load config file
    try:
        config.load_from_file(args.config)
    except:
        logger.warning(f"Could not load config file {args.config}, using defaults")

    # Command-line overrides
    if args.mac:
        config.bedjet_mac = args.mac
    if args.broker:
        config.mqtt_broker = args.broker

    # Validate required config
    if not config.bedjet_mac:
        logger.error("BedJet MAC address required! Use -m or config file")
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("BedJet MQTT Bridge v2.0")
    logger.info("=" * 60)
    logger.info(f"BedJet MAC:    {config.bedjet_mac}")
    logger.info(f"MQTT Broker:   {config.mqtt_broker}:{config.mqtt_port}")
    logger.info(f"MQTT User:     {config.mqtt_user}")
    logger.info(f"Topic Prefix:  {config.mqtt_topic_prefix}")
    logger.info(f"Temperature:   {'Fahrenheit' if config.use_fahrenheit else 'Celsius'}")
    logger.info("=" * 60)

    # Create and run bridge
    bridge = BedjetMqttBridge(config)
    bridge.setup_mqtt()
    bridge.setup_bedjet()
    bridge.run()


if __name__ == "__main__":
    main()
