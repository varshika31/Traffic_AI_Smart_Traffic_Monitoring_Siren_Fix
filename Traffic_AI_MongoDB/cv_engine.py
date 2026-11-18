"""
AI-Powered Smart Traffic Monitoring and Accident Prediction System
Computer Vision Pipeline: YOLOv8 Object Detection, Centroid Tracking & Speed Estimation
Author: Project Author
"""

import cv2
import time
import math
import threading
import numpy as np
from ultralytics import YOLO

from config import (
    MODEL_PATH, CONF_THRESHOLD, IOU_THRESHOLD,
    VEHICLE_CLASSES, CLASS_COLORS,
    DEFAULT_METERS_PER_PIXEL,
    DENSITY_LOW_MAX, DENSITY_MED_MAX
)
from database import record_snapshot, record_alert, update_session, update_location_risk, resolve_active_alerts
from alert_engine import classify_traffic_severity
from accident_predictor import predictor

class VehicleTracker:
    """
    Lightweight, robust centroid tracker for vehicle tracking across video frames.
    Calculates displacement vectors, speeds in km/h, and unique vehicle counts.
    """
    def __init__(self, max_disappeared=20, max_distance=120):
        self.next_object_id = 1
        self.objects = {}         # object_id -> (centroid_x, centroid_y)
        self.disappeared = {}     # object_id -> count of lost frames
        self.history = {}         # object_id -> list of (time, (cx, cy))
        self.speeds = {}          # object_id -> smoothed speed km/h
        self.classes = {}         # object_id -> class_name
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance
        self.total_unique_count = 0

    def register(self, centroid, class_name):
        obj_id = self.next_object_id
        self.objects[obj_id] = centroid
        self.disappeared[obj_id] = 0
        self.history[obj_id] = [(time.time(), centroid)]
        self.speeds[obj_id] = 0.0  # speed remains unavailable until a second observation
        self.classes[obj_id] = class_name
        self.next_object_id += 1
        self.total_unique_count += 1
        return obj_id

    def deregister(self, obj_id):
        if obj_id in self.objects:
            del self.objects[obj_id]
        if obj_id in self.disappeared:
            del self.disappeared[obj_id]
        if obj_id in self.history:
            del self.history[obj_id]
        if obj_id in self.speeds:
            del self.speeds[obj_id]
        if obj_id in self.classes:
            del self.classes[obj_id]

    def update(self, rects_with_classes, fps=15.0, meters_per_pixel=DEFAULT_METERS_PER_PIXEL):
        """
        rects_with_classes: list of ((startX, startY, endX, endY), class_name)
        """
        now = time.time()
        dt = 1.0 / max(5.0, fps)

        if len(rects_with_classes) == 0:
            for obj_id in list(self.disappeared.keys()):
                self.disappeared[obj_id] += 1
                if self.disappeared[obj_id] > self.max_disappeared:
                    self.deregister(obj_id)
            return self.objects, self.speeds

        input_centroids = []
        input_classes = []
        for (rect, cname) in rects_with_classes:
            cx = int((rect[0] + rect[2]) / 2.0)
            cy = int((rect[1] + rect[3]) / 2.0)
            input_centroids.append((cx, cy))
            input_classes.append(cname)

        if len(self.objects) == 0:
            for i in range(len(input_centroids)):
                self.register(input_centroids[i], input_classes[i])
        else:
            object_ids = list(self.objects.keys())
            object_centroids = list(self.objects.values())

            # Distance matrix
            D = np.zeros((len(object_centroids), len(input_centroids)), dtype=float)
            for i, oc in enumerate(object_centroids):
                for j, ic in enumerate(input_centroids):
                    D[i, j] = math.hypot(oc[0] - ic[0], oc[1] - ic[1])

            rows = D.min(axis=1).argsort()
            cols = D.argmin(axis=1)[rows]

            used_rows = set()
            used_cols = set()

            for (row, col) in zip(rows, cols):
                if row in used_rows or col in used_cols:
                    continue
                if D[row, col] > self.max_distance:
                    continue

                obj_id = object_ids[row]
                new_pt = input_centroids[col]
                old_pt = self.objects[obj_id]

                # Calculate speed
                disp_px = math.hypot(new_pt[0] - old_pt[0], new_pt[1] - old_pt[1])
                # Speed (m/s) = (disp_px * meters_per_pixel) / dt; in km/h: * 3.6
                inst_speed_kmh = (disp_px * meters_per_pixel / dt) * 3.6
                # Filter out stationary jitter or wild teleport jumps
                if inst_speed_kmh < 5.0:
                    inst_speed_kmh = 0.0
                elif inst_speed_kmh > 140.0:
                    inst_speed_kmh = 140.0

                # Exponential smoothing
                prev_speed = self.speeds.get(obj_id, inst_speed_kmh)
                self.speeds[obj_id] = round(0.7 * prev_speed + 0.3 * inst_speed_kmh, 1)

                self.objects[obj_id] = new_pt
                self.disappeared[obj_id] = 0
                self.history[obj_id].append((now, new_pt))
                if len(self.history[obj_id]) > 30:
                    self.history[obj_id].pop(0)

                used_rows.add(row)
                used_cols.add(col)

            unused_rows = set(range(len(object_centroids))) - used_rows
            unused_cols = set(range(len(input_centroids))) - used_cols

            for row in unused_rows:
                obj_id = object_ids[row]
                self.disappeared[obj_id] += 1
                if self.disappeared[obj_id] > self.max_disappeared:
                    self.deregister(obj_id)

            for col in unused_cols:
                self.register(input_centroids[col], input_classes[col])

        return self.objects, self.speeds


class VideoProcessingPipeline:
    """
    Main thread-safe video processing pipeline combining:
    - YOLOv8 Object Detection
    - Centroid Multi-Vehicle Tracking & Speed Estimation
    - Real-Time Traffic Density & Area Occupancy Computation
    - Image-based Road Visibility Estimation
    - Accident Risk Prediction & Alert Dispatching
    - MJPEG Frame Streaming
    """

    def __init__(self):
        print(f"Loading YOLO model from {MODEL_PATH}...")
        self.model = YOLO(MODEL_PATH)
        print("YOLO model loaded.")
        
        self.lock = threading.Lock()
        self.is_running = False
        self.is_paused = False
        self.cap = None
        self.thread = None

        # Session & Environment state
        self.session_id = None
        self.video_path = None
        self.location_id = None
        self.location_name = 'Unassigned benchmark video'
        self.weather = 'Clear'
        self.road_condition = 'Normal'
        self.visibility_override = 'Auto'  # 'Auto', 'Clear', 'Obstructed'
        self.use_ml_model = False

        # Metrics state
        self.current_frame = None
        self.frame_number = 0
        self.total_frames = 0
        self.fps = 15.0

        self.tracker = VehicleTracker()
        self.vehicle_counts = {
            'total_in_frame': 0,
            'unique_total': 0,
            'car': 0,
            'motorcycle': 0,
            'bus': 0,
            'truck': 0,
            'bicycle': 0
        }
        self.density_level = 'Low'
        self.density_score = 15.0
        self.avg_speed_kmh = 0.0
        self.speed_estimate_available = False
        self.visibility_score = 95.0
        self.accident_risk = {
            'risk_score': 18.0,
            'risk_level': 'LOW',
            'level_label': 'Low Risk',
            'badge_color': '#10b981',
            'warnings': ['Traffic flow is optimal.'],
            'recommendations': ['Maintain standard surveillance.'],
            'contributions': {},
            'factors_list': ['Normal conditions']
        }

    def configure_environment(self, weather=None, road_condition=None, visibility=None, location_id=None, location_name=None, use_ml=None):
        with self.lock:
            if weather is not None:
                self.weather = weather
            if road_condition is not None:
                self.road_condition = road_condition
            if visibility is not None:
                self.visibility_override = visibility
            if location_id is not None:
                self.location_id = location_id
            if location_name is not None:
                self.location_name = location_name
            if use_ml is not None:
                self.use_ml_model = bool(use_ml)

    def start(self, video_path, session_id, location_id=None, location_name='Unassigned monitoring location', weather='Clear', road_cond='Normal', visibility='Auto'):
        self.stop()
        with self.lock:
            self.video_path = video_path
            self.session_id = session_id
            self.location_id = location_id
            self.location_name = location_name
            self.weather = weather
            self.road_condition = road_cond
            self.visibility_override = visibility
            self.frame_number = 0
            self.tracker = VehicleTracker()
            self.is_running = False
            self.is_paused = False

            self.cap = cv2.VideoCapture(video_path)
            if not self.cap.isOpened():
                self.cap.release()
                self.cap = None
                raise ValueError('OpenCV could not open this video. Check the file format and codec.')
            self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
            self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 15.0
            self.is_running = True

        self.thread = threading.Thread(target=self._processing_loop, daemon=True)
        self.thread.start()
        print(f"Started video processing thread for {video_path} [Session: {session_id}]")

    def pause(self):
        with self.lock:
            self.is_paused = True

    def resume(self):
        with self.lock:
            self.is_paused = False

    def reset(self):
        with self.lock:
            if self.cap:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self.frame_number = 0
            self.tracker = VehicleTracker()
            self.is_paused = False

    def stop(self):
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.5)
        with self.lock:
            if self.cap:
                self.cap.release()
                self.cap = None

    def _estimate_visibility(self, frame):
        """Estimate road visibility from image contrast and Laplacian blur variance."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        mean_lum = float(np.mean(gray))

        # Sharp daylight frame has lap_var > 150, mean_lum between 70-180
        # Fog/blur reduces lap_var < 50; night/darkness reduces mean_lum < 40
        vis_index = min(100.0, max(15.0, (lap_var / 2.0) + (mean_lum / 2.5)))
        return round(vis_index, 1)

    def _processing_loop(self):
        last_snapshot_time = 0
        last_alert_time = 0

        while self.is_running:
            if self.is_paused:
                time.sleep(0.1)
                continue

            with self.lock:
                if not self.cap or not self.cap.isOpened():
                    break
                ret, frame = self.cap.read()
                if not ret:
                    # Loop video continuously for real-time surveillance demo
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = self.cap.read()
                    if not ret:
                        break

                self.frame_number += 1
                h, w = frame.shape[:2]

            # 1. Image-based Visibility Analysis
            auto_visibility = self._estimate_visibility(frame)
            if self.visibility_override == 'Obstructed':
                effective_visibility = 25.0
            elif self.visibility_override == 'Clear':
                effective_visibility = 95.0
            else:
                effective_visibility = auto_visibility

            # 2. YOLO Object Detection
            results = self.model(frame, conf=CONF_THRESHOLD, iou=IOU_THRESHOLD, verbose=False)

            detected_rects = []
            counts_in_frame = {'car': 0, 'motorcycle': 0, 'bus': 0, 'truck': 0, 'bicycle': 0}
            total_bbox_area = 0

            for r in results:
                boxes = r.boxes
                for box in boxes:
                    cls_id = int(box.cls[0])
                    conf = float(box.conf[0])
                    if cls_id in VEHICLE_CLASSES:
                        cname = VEHICLE_CLASSES[cls_id]
                        counts_in_frame[cname] = counts_in_frame.get(cname, 0) + 1
                        xyxy = box.xyxy[0].cpu().numpy().astype(int)
                        x1, y1, x2, y2 = xyxy
                        detected_rects.append(((x1, y1, x2, y2), cname))
                        total_bbox_area += (x2 - x1) * (y2 - y1)

            total_in_frame = sum(counts_in_frame.values())

            # 3. Centroid Tracking & Speed Estimation
            objects, speeds = self.tracker.update(detected_rects, fps=self.fps)

            # Calculate average speed
            tracked_speeds = [value for object_id, value in speeds.items()
                              if len(self.tracker.history.get(object_id, [])) >= 2]
            if tracked_speeds:
                avg_speed = round(float(np.mean(tracked_speeds)), 1)
                speed_estimate_available = True
            else:
                avg_speed = 0.0
                speed_estimate_available = False
            # A neutral baseline is used internally when no track speed is available;
            # the UI explicitly marks the speed estimate unavailable.
            risk_speed_input = avg_speed if speed_estimate_available else 65.0

            # 4. Traffic Density Estimation
            frame_area = w * h
            occupancy_ratio = (total_bbox_area / float(frame_area)) * 100.0

            if total_in_frame <= DENSITY_LOW_MAX and occupancy_ratio < 15.0:
                density_level = 'Low'
                density_score = min(35.0, max(10.0, total_in_frame * 7.0))
            elif total_in_frame <= DENSITY_MED_MAX or occupancy_ratio < 35.0:
                density_level = 'Medium'
                density_score = min(68.0, 36.0 + total_in_frame * 3.5)
            else:
                density_level = 'High'
                density_score = min(100.0, 70.0 + total_in_frame * 2.5)

            # 5. Accident Risk Prediction
            if self.use_ml_model:
                risk_data = predictor.predict_ml(
                    density_input=density_score,
                    speed_kmh=risk_speed_input,
                    visibility_input=effective_visibility,
                    weather=self.weather,
                    road_condition=self.road_condition,
                    location_name=self.location_name
                )
            else:
                risk_data = predictor.predict_rule_based(
                    density_input=density_score,
                    speed_kmh=risk_speed_input,
                    visibility_input=effective_visibility,
                    weather=self.weather,
                    road_condition=self.road_condition,
                    location_name=self.location_name
                )

            # 6. Annotate Visual Output on Frame
            annotated_frame = frame.copy()

            # Draw vehicle bounding boxes with corner accents and labels
            for ((x1, y1, x2, y2), cname) in detected_rects:
                color = CLASS_COLORS.get(cname, (0, 255, 255))
                # Bounding rectangle
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)

                # Find closest tracked object for speed badge
                cx, cy = int((x1 + x2) / 2), int((y1 + y2) / 2)
                best_id = None
                best_dist = 60
                for oid, (ox, oy) in objects.items():
                    d = math.hypot(cx - ox, cy - oy)
                    if d < best_dist:
                        best_dist = d
                        best_id = oid

                spd_str = f"{speeds.get(best_id, 50.0):.0f} km/h" if best_id else ""
                label_text = f"#{best_id or ''} {cname.upper()} {spd_str}".strip()

                # Label background tag
                (tw, th), baseline = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
                tag_y = max(y1 - 6, th + 4)
                cv2.rectangle(annotated_frame, (x1, tag_y - th - 4), (x1 + tw + 8, tag_y + 2), color, -1)
                cv2.putText(annotated_frame, label_text, (x1 + 4, tag_y - 2),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 0, 0), 1, cv2.LINE_AA)

            # Draw Modern HUD Header Banner
            hud_h = 58
            overlay = annotated_frame.copy()
            cv2.rectangle(overlay, (0, 0), (w, hud_h), (15, 23, 42), -1)  # Slate dark navy
            cv2.addWeighted(overlay, 0.85, annotated_frame, 0.15, 0, annotated_frame)
            cv2.line(annotated_frame, (0, hud_h), (w, hud_h), (51, 65, 85), 1)

            # HUD Stats: Vehicles, Density, Avg Speed, Risk Badge
            # 1. Location & Total
            cv2.putText(annotated_frame, f"AI TRAFFIC CAM // {self.location_name[:28]}", (14, 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.48, (148, 163, 184), 1, cv2.LINE_AA)
            cv2.putText(annotated_frame, f"VEHICLES: {total_in_frame} (Cars:{counts_in_frame['car']} Trk:{counts_in_frame['truck']} Bus:{counts_in_frame['bus']} Bike:{counts_in_frame['motorcycle']})",
                        (14, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 1, cv2.LINE_AA)

            # 2. Density Badge
            density_color = (16, 185, 129) if density_level == 'Low' else (245, 158, 11) if density_level == 'Medium' else (239, 68, 68)
            cv2.putText(annotated_frame, f"DENSITY: {density_level.upper()}", (w - 380, 26),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.50, density_color, 2, cv2.LINE_AA)
            cv2.putText(annotated_frame, f"AVG SPEED: {avg_speed:.0f} km/h (Est)", (w - 380, 46),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.44, (203, 213, 225), 1, cv2.LINE_AA)

            # 3. Accident Risk Meter Badge
            risk_color = (16, 185, 129) if risk_data['risk_level'] == 'LOW' else (245, 158, 11) if risk_data['risk_level'] == 'MEDIUM' else (239, 68, 68)
            cv2.rectangle(annotated_frame, (w - 170, 8), (w - 12, 50), risk_color, 2)
            cv2.putText(annotated_frame, f"RISK: {risk_data['risk_score']}%", (w - 158, 26),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.54, risk_color, 2, cv2.LINE_AA)
            cv2.putText(annotated_frame, f"[{risk_data['risk_level']} RISK]", (w - 158, 44),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)

            # Alarm severity is an operator notification level, not a confirmed incident.
            alert_severity = classify_traffic_severity(risk_data.get('risk_score', 0), density_level)
            if alert_severity:
                risk_data['risk_level'] = alert_severity
                risk_data['level_label'] = f'{alert_severity.title()} Risk'
                if alert_severity in ('HIGH', 'CRITICAL'):
                    risk_data['badge_color'] = '#ef4444'
                elif alert_severity == 'MEDIUM':
                    risk_data['badge_color'] = '#f59e0b'
            if not speed_estimate_available:
                risk_data.setdefault('warnings', []).append('Vehicle speed estimate unavailable in this sample; a neutral baseline is used internally for the risk index.')

            # Update Internal State
            with self.lock:
                self.current_frame = annotated_frame
                self.vehicle_counts = {
                    'total_in_frame': total_in_frame,
                    'unique_total': self.tracker.total_unique_count,
                    'car': counts_in_frame['car'],
                    'motorcycle': counts_in_frame['motorcycle'],
                    'bus': counts_in_frame['bus'],
                    'truck': counts_in_frame['truck'],
                    'bicycle': counts_in_frame['bicycle']
                }
                self.density_level = density_level
                self.density_score = round(density_score, 1)
                self.avg_speed_kmh = avg_speed
                self.speed_estimate_available = speed_estimate_available
                self.visibility_score = round(effective_visibility, 1)
                self.accident_risk = risk_data

            # Database Snapshots (every 3 seconds)
            now = time.time()
            if now - last_snapshot_time >= 3.0:
                last_snapshot_time = now
                try:
                    record_snapshot(
                        session_id=self.session_id,
                        frame_number=self.frame_number,
                        vehicle_count=total_in_frame,
                        cars=counts_in_frame['car'],
                        bikes=counts_in_frame['motorcycle'],
                        buses=counts_in_frame['bus'],
                        trucks=counts_in_frame['truck'],
                        density=density_level,
                        density_score=density_score,
                        avg_speed=avg_speed,
                        visibility=effective_visibility,
                        weather=self.weather,
                        road_cond=self.road_condition,
                        risk_score=risk_data['risk_score'],
                        risk_level=risk_data['level_label'],
                        location_name=self.location_name,
                        location_id=self.location_id,
                        bicycles=counts_in_frame['bicycle']
                    )
                    update_session(
                        session_id=self.session_id,
                        processed_frames=self.frame_number,
                        avg_density=density_level,
                        max_risk_score=risk_data['risk_score'],
                        total_vehicles=self.tracker.total_unique_count
                    )
                    update_location_risk(
                        loc_id=self.location_id,
                        risk_score=risk_data['risk_score'],
                        risk_level=risk_data['level_label'],
                        density=density_level
                    )
                except Exception as ex:
                    print("Snapshot record error:", ex)

            # Risk-level alarm engine. This is a traffic-risk warning, never a
            # confirmed-accident notification. Severity is based on measured
            # prototype risk score and observed density only.
            if now - last_alert_time >= 8.0:
                score = float(risk_data.get('risk_score', 0) or 0)
                severity = classify_traffic_severity(score, density_level)
                if severity:
                    alert_type = 'TRAFFIC_RISK'
                    reason = (risk_data.get('warnings') or [f'{severity} traffic-risk threshold reached.'])[0]
                    action = risk_data.get('suggested_action') or 'Review the camera feed and follow local traffic-control procedures.'
                else:
                    try:
                        resolve_active_alerts(session_id=self.session_id, location_name=self.location_name)
                    except Exception as ex:
                        print("Alert resolution error:", ex)
                if severity:
                    last_alert_time = now
                    try:
                        record_alert(
                            session_id=self.session_id,
                            location_name=self.location_name,
                            alert_type=alert_type,
                            risk_score=score,
                            risk_level=severity,
                            message=reason,
                            recommended_action=action
                        )
                    except Exception as ex:
                        print("Alert record error:", ex)

            # Pace loop to roughly match target FPS
            time.sleep(1.0 / max(10.0, self.fps))

        # Persist the final session state when the stream is stopped or fails.
        failed_while_running = bool(self.is_running)
        if failed_while_running:
            with self.lock:
                self.is_running = False
        try:
            final_status = 'failed' if failed_while_running else 'stopped'
            update_session(self.session_id, processed_frames=self.frame_number, status=final_status)
        except Exception as ex:
            print("Could not persist final session state:", ex)

    def get_latest_jpeg(self):
        """Encode current annotated frame as JPEG for MJPEG stream."""
        with self.lock:
            if self.current_frame is None:
                # Return placeholder frame if video hasn't produced frame yet
                blank = np.zeros((480, 720, 3), dtype=np.uint8)
                cv2.putText(blank, "INITIALIZING AI TRAFFIC MONITOR...", (100, 240),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (148, 163, 184), 2)
                ret, jpeg = cv2.imencode('.jpg', blank)
                return jpeg.tobytes()

            ret, jpeg = cv2.imencode('.jpg', self.current_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
            if ret:
                return jpeg.tobytes()
            return None

    def get_status(self):
        with self.lock:
            return {
                'is_running': self.is_running,
                'is_paused': self.is_paused,
                'session_id': self.session_id,
                'frame_number': self.frame_number,
                'total_frames': self.total_frames,
                'fps': self.fps,
                'location_id': self.location_id,
                'location_name': self.location_name,
                'weather': self.weather,
                'road_condition': self.road_condition,
                'visibility_override': self.visibility_override,
                'use_ml_model': self.use_ml_model,
                'counts': self.vehicle_counts,
                'density_level': self.density_level,
                'density_score': self.density_score,
                'avg_speed_kmh': self.avg_speed_kmh,
                'speed_estimate_available': self.speed_estimate_available,
                'visibility_score': self.visibility_score,
                'risk': self.accident_risk
            }

# Global singleton pipeline
pipeline = VideoProcessingPipeline()
