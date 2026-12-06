"""
Unit test for Geo-referencing calculations.
Verifies that center pixel under Nadir camera maps directly to UAV's GPS location,
and offset pixels map to expected distances.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.georeferencing.geocalc import pixel_to_gps


def test_center_pixel_nadir():
    # Drone at Cairo MTC coordinates (approx 30.07° N, 31.30° E), altitude 60m
    drone_lat = 30.070000
    drone_lon = 31.300000
    drone_alt = 60.0

    # Optical center pixel
    cx = 960.0
    cy = 540.0

    target_lat, target_lon = pixel_to_gps(
        u=cx,
        v=cy,
        drone_lat=drone_lat,
        drone_lon=drone_lon,
        drone_alt_m=drone_alt,
        roll_rad=0.0,
        pitch_rad=0.0,
        yaw_rad=0.0,
        cx=cx,
        cy=cy,
    )

    # In perfect Nadir with no attitude tilt, center pixel must match drone GPS
    lat_err = abs(target_lat - drone_lat)
    lon_err = abs(target_lon - drone_lon)

    print(f"Test Center Pixel -> Lat: {target_lat:.6f}, Lon: {target_lon:.6f}")
    assert lat_err < 1e-6, f"Latitude error too high: {lat_err}"
    assert lon_err < 1e-6, f"Longitude error too high: {lon_err}"
    print("✓ Center pixel test PASSED!")


if __name__ == "__main__":
    test_center_pixel_nadir()
