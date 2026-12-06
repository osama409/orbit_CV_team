"""
MAVLink Telemetry & Command Bridge for ORBIT UAV.
Reads GPS, Altitude, and Attitude (Roll, Pitch, Yaw) for Geo-referencing,
and triggers the payload release servo.
"""

import time
from pymavlink import mavutil


class MavlinkBridge:
    def __init__(self, connection_string: str = "udp:127.0.0.1:14550", baud: int = 115200):
        self.connection_string = connection_string
        self.baud = baud
        self.master = None
        self.latest_telemetry = {
            "lat": 0.0,
            "lon": 0.0,
            "alt_m": 0.0,
            "roll": 0.0,
            "pitch": 0.0,
            "yaw": 0.0,
            "timestamp": 0.0,
        }

    def connect(self):
        """Establishes MAVLink connection and waits for heartbeat."""
        print(f"[MAVLink] Connecting to {self.connection_string}...")
        self.master = mavutil.mavlink_connection(self.connection_string, baud=self.baud)
        self.master.wait_heartbeat()
        print(f"[MAVLink] Heartbeat received from system (ID {self.master.target_system})")

    def update(self):
        """Polls incoming MAVLink messages and updates latest telemetry cache."""
        if not self.master:
            return

        while True:
            msg = self.master.recv_match(type=["GLOBAL_POSITION_INT", "ATTITUDE"], blocking=False)
            if not msg:
                break

            msg_type = msg.get_type()
            if msg_type == "GLOBAL_POSITION_INT":
                self.latest_telemetry["lat"] = msg.lat / 1e7
                self.latest_telemetry["lon"] = msg.lon / 1e7
                self.latest_telemetry["alt_m"] = msg.relative_alt / 1e3  # Alt Above Ground Level
                self.latest_telemetry["timestamp"] = time.time()
            elif msg_type == "ATTITUDE":
                self.latest_telemetry["roll"] = msg.roll
                self.latest_telemetry["pitch"] = msg.pitch
                self.latest_telemetry["yaw"] = msg.yaw

    def get_telemetry(self) -> dict:
        self.update()
        return self.latest_telemetry

    def trigger_payload_drop(self, servo_channel: int = 9, pwm_value: int = 1900):
        """
        Sends MAV_CMD_DO_SET_SERVO command to release the airdrop payload mechanism.
        """
        if not self.master:
            print("[MAVLink ERROR] Not connected.")
            return

        print(f"[MAVLink] Triggering Servo Channel {servo_channel} with PWM {pwm_value} for Airdrop...")
        self.master.mav.command_long_send(
            self.master.target_system,
            self.master.target_component,
            mavutil.mavlink.MAV_CMD_DO_SET_SERVO,
            0,              # Confirmation
            servo_channel,  # Param 1: Servo channel
            pwm_value,      # Param 2: PWM value
            0, 0, 0, 0, 0   # Unused params
        )
