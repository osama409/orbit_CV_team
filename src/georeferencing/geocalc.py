"""
Geo-referencing & Coordinate Transformation Module for ORBIT UAV.
Converts 2D image pixel coordinates (u, v) into global WGS-84 (Lat, Lon)
using UAV telemetry (GPS, Altitude, Attitude: Roll/Pitch/Yaw) and Gimbal angles.
"""

import math
import numpy as np

EARTH_RADIUS = 6378137.0  # WGS-84 equatorial radius in meters


def get_rotation_matrix(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """
    Computes NED to Body rotation matrix given Roll, Pitch, Yaw in radians.
    Standard Z-Y-X Tait-Bryan angles convention.
    """
    cr = math.cos(roll)
    sr = math.sin(roll)
    cp = math.cos(pitch)
    sp = math.sin(pitch)
    cy = math.cos(yaw)
    sy = math.sin(yaw)

    R_z = np.array([
        [cy, -sy, 0],
        [sy,  cy, 0],
        [ 0,   0, 1]
    ])
    R_y = np.array([
        [ cp, 0, sp],
        [  0, 1,  0],
        [-sp, 0, cp]
    ])
    R_x = np.array([
        [1,  0,   0],
        [0, cr, -sr],
        [0, sr,  cr]
    ])

    # R_ned_to_body = R_x @ R_y @ R_z
    # We need R_body_to_ned (transpose / inverse)
    R_body_to_ned = (R_z @ R_y @ R_x)
    return R_body_to_ned


def pixel_to_gps(
    u: float,
    v: float,
    drone_lat: float,
    drone_lon: float,
    drone_alt_m: float,
    roll_rad: float = 0.0,
    pitch_rad: float = 0.0,
    yaw_rad: float = 0.0,
    fx: float = 1146.5,
    fy: float = 1146.5,
    cx: float = 960.0,
    cy: float = 540.0,
    gimbal_pitch_rad: float = -math.pi / 2,  # Pointing straight down (Nadir)
) -> tuple[float, float]:
    """
    Calculates ground target GPS (Lat, Lon) given pixel coordinates and UAV state.

    :param u: X pixel coordinate in image
    :param v: Y pixel coordinate in image
    :param drone_lat: UAV latitude in degrees
    :param drone_lon: UAV longitude in degrees
    :param drone_alt_m: UAV altitude Above Ground Level (AGL) in meters
    :param roll_rad: UAV roll in radians
    :param pitch_rad: UAV pitch in radians
    :param yaw_rad: UAV yaw in radians (Heading from North)
    :param fx, fy, cx, cy: Camera intrinsic parameters
    :param gimbal_pitch_rad: Gimbal pitch relative to body (default -pi/2 for Nadir)
    :return: (target_lat, target_lon) in degrees
    """
    if drone_alt_m <= 0:
        raise ValueError("Drone altitude AGL must be positive.")

    # 1. Normalized camera ray vector [x_c, y_c, 1]
    x_c = (u - cx) / fx
    y_c = (v - cy) / fy
    ray_cam = np.array([x_c, y_c, 1.0])
    ray_cam = ray_cam / np.linalg.norm(ray_cam)

    # 2. Camera to Body Rotation
    # For a 3-axis gimbal stabilized Nadir view, camera optical axis (Z_cam) points Down (Z_body)
    # X_cam points Right (Y_body), Y_cam points Down relative to forward (-X_body)
    # Standard nadir gimbal orientation matrix:
    R_cam_to_body = np.array([
        [0,  1, 0],
        [1,  0, 0],
        [0,  0, 1]
    ])

    # 3. UAV Body to NED Rotation
    R_body_to_ned = get_rotation_matrix(roll_rad, pitch_rad, yaw_rad)

    # Ray in NED (North, East, Down)
    ray_ned = R_body_to_ned @ (R_cam_to_body @ ray_cam)

    # Down component must be positive (pointing towards ground)
    if ray_ned[2] <= 0:
        # Ray points upward or horizontal, no ground intersection
        return drone_lat, drone_lon

    # 4. Ray-plane intersection with ground (Z = drone_alt_m)
    # scale factor t such that t * ray_ned[2] = drone_alt_m
    t = drone_alt_m / ray_ned[2]
    delta_north = t * ray_ned[0]
    delta_east = t * ray_ned[1]

    # 5. Geodetic conversion to Latitude & Longitude (WGS-84)
    delta_lat = (delta_north / EARTH_RADIUS) * (180.0 / math.pi)
    delta_lon = (delta_east / (EARTH_RADIUS * math.cos(math.radians(drone_lat)))) * (180.0 / math.pi)

    target_lat = drone_lat + delta_lat
    target_lon = drone_lon + delta_lon

    return target_lat, target_lon
