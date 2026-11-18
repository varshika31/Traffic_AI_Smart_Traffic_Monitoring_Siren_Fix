# Phase 3 — Traffic Prediction Engine Model Card

## Detection
- YOLOv8 nano weights (`yolov8n.pt`) detect the supported COCO vehicle classes configured in `config.py`.
- OpenCV reads frames and draws detection overlays.
- The centroid tracker associates detections across frames. It is a lightweight tracker and can lose IDs during occlusion or abrupt movement. Direction classification and time-in-zone/dwell-time reporting are not implemented in this revision.

## Traffic metrics
- Vehicle count is the number of supported detections in the current frame.
- Density is a prototype heuristic using count thresholds and bounding-box occupancy.
- Speed is approximate and relies on a fixed meters-per-pixel calibration constant. It is not reliable across arbitrary camera angles until each camera is calibrated. If no track speed is available, the UI shows N/A; a neutral internal speed baseline is disclosed for risk scoring.

## Risk and prediction distinctions
- **Vehicle detection:** identifies supported object classes in a frame.
- **Congestion forecast:** a heuristic horizon estimate from current prototype metrics, not a trained time-series model.
- **Accident-risk assessment:** rule-based scoring from density, speed input, visibility, weather and road-condition selections.
- **Actual accident detection:** not implemented. No alert is labelled as a confirmed collision.

The optional Decision Tree is trained at runtime on 300 synthetic examples generated from the rule-based score with small noise. It has no independent labelled accident ground truth. Do not report accuracy, precision, recall, F1, ROC-AUC or calibrated probabilities for it.

## Evaluation plan
To evaluate a future trained model, collect legally usable, time-stamped and geographically relevant traffic/incident data; define the prediction horizon and event label; split by time and location; compare with baseline models; report precision, recall, F1, confusion matrix, false-alarm rate and calibration; document class imbalance and failure cases. No empirical metrics are claimed in this repository.

## Intended use
Educational prototype and operator decision-support demonstration only. Not for emergency dispatch, public-road signal control, enforcement, or safety-critical decisions.
