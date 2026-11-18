"""
AI-Powered Smart Traffic Monitoring and Accident Prediction System
System Configuration: Model Paths, Camera Presets, Calibration & Risk Thresholds
Author: Project Author
"""

import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Data & Upload Paths
DATA_DIR = os.path.join(BASE_DIR, 'data')
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')
SAMPLE_DIR = os.path.join(BASE_DIR, 'static', 'samples')
# Database persistence is handled by MongoDB (see database.py and .env.example).

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(SAMPLE_DIR, exist_ok=True)

# YOLO Model Configuration
MODEL_PATH = os.path.join(BASE_DIR, 'yolov8n.pt')
CONF_THRESHOLD = 0.25
IOU_THRESHOLD = 0.45

# COCO Vehicle Classes: 2: car, 3: motorcycle, 5: bus, 7: truck, 1: bicycle
VEHICLE_CLASSES = {
    1: 'bicycle',
    2: 'car',
    3: 'motorcycle',
    5: 'bus',
    7: 'truck'
}

CLASS_COLORS = {
    'car': (0, 215, 255),        # Golden Amber / Yellow
    'motorcycle': (255, 128, 0), # Azure Blue
    'bus': (0, 255, 128),        # Bright Mint
    'truck': (255, 0, 128),      # Violet / Magenta
    'bicycle': (255, 255, 0),    # Cyan
    'default': (200, 200, 200)
}

# Speed Estimation Calibration
# Placeholder scale only. Calibrate per camera; arbitrary video geometry is not reliable.
try:
    DEFAULT_METERS_PER_PIXEL = float(os.getenv('DEFAULT_METERS_PER_PIXEL', '0.065'))
except ValueError:
    DEFAULT_METERS_PER_PIXEL = 0.065
if not 0.0001 <= DEFAULT_METERS_PER_PIXEL <= 10.0:
    DEFAULT_METERS_PER_PIXEL = 0.065
SPEED_SMOOTHING_WINDOW = 5

# Traffic Density Thresholds
DENSITY_LOW_MAX = 4
DENSITY_MED_MAX = 10
# > 10 is considered HIGH density

# Risk Categories
RISK_LOW_MAX = 39.0
RISK_MED_MAX = 69.0
# >= 70.0 is HIGH RISK

# Configured Hyderabad monitoring locations. The reference coordinates below
# identify localities/junctions for the map; they are not surveyed camera
# coordinates and do not imply that cameras or feeds are installed.
DEFAULT_LOCATION_ID = 'HYD-01'
DEFAULT_LOCATION_IDS = tuple(f'HYD-{number:02d}' for number in range(1, 9))
LEGACY_LOCATION_IDS = tuple(f'LOC-{number:02d}' for number in range(1, 6))
JUNCTION_REFERENCE_SOURCE = 'OpenStreetMap Nominatim'

DEFAULT_LOCATIONS = [
    {'id': 'HYD-01', 'name': 'Ameerpet', 'lat': None, 'lng': None,
     'junction_lat': 17.4375012, 'junction_lng': 78.4482505,
     'junction_reference_kind': 'locality', 'junction_osm_type': 'node', 'junction_osm_id': 2461447803,
     'junction_coordinate_source': JUNCTION_REFERENCE_SOURCE,
     'speed_limit': None, 'accident_history': None, 'location_verified': False},
    {'id': 'HYD-02', 'name': 'Punjagutta', 'lat': None, 'lng': None,
     'junction_lat': 17.4268561, 'junction_lng': 78.4524552,
     'junction_reference_kind': 'junction', 'junction_osm_type': 'way', 'junction_osm_id': 312362517,
     'junction_coordinate_source': JUNCTION_REFERENCE_SOURCE,
     'speed_limit': None, 'accident_history': None, 'location_verified': False},
    {'id': 'HYD-03', 'name': 'Gachibowli', 'lat': None, 'lng': None,
     'junction_lat': 17.4436222, 'junction_lng': 78.3519638,
     'junction_reference_kind': 'locality', 'junction_osm_type': 'node', 'junction_osm_id': 701232038,
     'junction_coordinate_source': JUNCTION_REFERENCE_SOURCE,
     'speed_limit': None, 'accident_history': None, 'location_verified': False},
    {'id': 'HYD-04', 'name': 'HITEC City', 'lat': None, 'lng': None,
     'junction_lat': 17.4490055, 'junction_lng': 78.3831376,
     'junction_reference_kind': 'locality', 'junction_osm_type': 'node', 'junction_osm_id': 6444553239,
     'junction_coordinate_source': JUNCTION_REFERENCE_SOURCE,
     'speed_limit': None, 'accident_history': None, 'location_verified': False},
    {'id': 'HYD-05', 'name': 'Secunderabad', 'lat': None, 'lng': None,
     'junction_lat': 17.4337246, 'junction_lng': 78.5006827,
     'junction_reference_kind': 'locality', 'junction_osm_type': 'node', 'junction_osm_id': 2460862103,
     'junction_coordinate_source': JUNCTION_REFERENCE_SOURCE,
     'speed_limit': None, 'accident_history': None, 'location_verified': False},
    {'id': 'HYD-06', 'name': 'LB Nagar', 'lat': None, 'lng': None,
     'junction_lat': 17.3501617, 'junction_lng': 78.5510938,
     'junction_reference_kind': 'locality', 'junction_osm_type': 'node', 'junction_osm_id': 1323176691,
     'junction_coordinate_source': JUNCTION_REFERENCE_SOURCE,
     'speed_limit': None, 'accident_history': None, 'location_verified': False},
    {'id': 'HYD-07', 'name': 'Uppal', 'lat': None, 'lng': None,
     'junction_lat': 17.4025091, 'junction_lng': 78.5612562,
     'junction_reference_kind': 'locality', 'junction_osm_type': 'node', 'junction_osm_id': 2942958218,
     'junction_coordinate_source': JUNCTION_REFERENCE_SOURCE,
     'speed_limit': None, 'accident_history': None, 'location_verified': False},
    {'id': 'HYD-08', 'name': 'Mehdipatnam', 'lat': None, 'lng': None,
     'junction_lat': 17.3942627, 'junction_lng': 78.4342514,
     'junction_reference_kind': 'locality', 'junction_osm_type': 'node', 'junction_osm_id': 2461496899,
     'junction_coordinate_source': JUNCTION_REFERENCE_SOURCE,
     'speed_limit': None, 'accident_history': None, 'location_verified': False}
]
