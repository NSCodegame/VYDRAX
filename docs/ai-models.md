# VYDRAX Platform — AI Models & Detection Pipeline

## Overview

The AI pipeline is modular. Every detector implements `BaseDetector` from `app/ai/base.py`. Each detector can operate in two modes:

- **Real mode** — requires the corresponding model weights to be installed in the `models/` directory.
- **Demo/simulated mode** — generates plausible but clearly-labelled detections without any external weights. All simulated detections carry `is_simulated=True` and are displayed with a `[SIMULATED]` badge in the UI.

The platform enters demo mode automatically when weights are absent or when `DEMO_MODE=true` is set in the environment.

---

## BaseDetector Interface

**File:** `backend/app/ai/base.py`

All detectors extend this abstract class:

```python
class BaseDetector(ABC):
    name: str                    # unique registry key
    _initialised: bool

    def initialize(self) -> None:   # load weights; set _initialised = True
    def detect(self, frame) -> List[Detection]:  # run inference on BGR frame
    def cleanup(self) -> None       # release resources
    @property
    def is_ready(self) -> bool
```

The `Detection` dataclass carries a single inference result:

| Field | Type | Description |
|---|---|---|
| `type` | str | Detection category (see `DetectionType` enum) |
| `confidence` | float | Confidence score 0.0–1.0 |
| `bbox` | tuple(4 floats) | Normalised (x1, y1, x2, y2) coordinates 0–1 |
| `metadata` | dict | Detector-specific supplementary data |
| `timestamp` | float | Unix epoch when detection was made |
| `is_simulated` | bool | True for all demo-mode detections |
| `track_id` | int or None | Track ID assigned by SimpleIOUTracker |

---

## 1. YOLO Object Detector

**File:** `backend/app/ai/detection/yolo_detector.py`  
**Registry name:** `yolo`

### Purpose
Detects persons and vehicles in video frames using YOLOv8. The primary source of `PERSON` and `VEHICLE` detections consumed by all activity analysers.

### Model File
Default: `yolov8n.pt` (nano variant). Loaded from the path in `model_path` parameter (default: `./yolov8n.pt`, searched in `AI_MODELS_DIR`).

The Ultralytics library auto-downloads `yolov8n.pt` from GitHub on first use if internet access is available. For air-gapped deployments, place the file manually.

### Input
BGR numpy array (OpenCV frame), any resolution.

### Output
List of `Detection` objects with types `person`, `vehicle`, or `object`. Bounding boxes are normalised 0–1. Metadata includes `class_id` (COCO class integer) and `label` (human-readable class name).

### Demo Mode Behaviour
Generates 0–4 random detections per frame with random bounding boxes and confidence values between 0.55 and 0.95. All are marked `is_simulated=True`.

### Supplying Real Weights
1. Download `yolov8n.pt` (or a larger variant: `yolov8s.pt`, `yolov8m.pt`) from [https://github.com/ultralytics/assets](https://github.com/ultralytics/assets).
2. Place the file in `backend/models/`.
3. Set `AI_MODELS_DIR=./models` and `DEMO_MODE=false` in `.env`.
4. Set the model path via constructor parameter or update the default in `yolo_detector.py`.

### Configuration
| Parameter | Default | Env Var |
|---|---|---|
| `confidence_threshold` | `0.5` | `DETECTION_CONFIDENCE_THRESHOLD` |
| `demo_mode` | `true` | `DEMO_MODE` |

---

## 2. Pose Estimator

**File:** `backend/app/ai/detection/pose_estimator.py`  
**Registry name:** `pose`

### Purpose
Estimates human body keypoints (skeleton) using YOLOv8-pose. Outputs are consumed by `FallAnalyser` to detect falls and distress postures.

### Model File
`yolov8n-pose.pt` — the pose estimation variant of YOLOv8 nano.

### Input
BGR numpy array.

### Output
`Detection` objects with type `pose`. Metadata contains a `keypoints` list of `[x, y, confidence]` triples for 17 body landmarks (COCO keypoint format):

```
0: Nose       1: Left Eye     2: Right Eye    3: Left Ear
4: Right Ear  5: Left Shoulder 6: Right Shoulder
7: Left Elbow 8: Right Elbow  9: Left Wrist  10: Right Wrist
11: Left Hip  12: Right Hip   13: Left Knee  14: Right Knee
15: Left Ankle 16: Right Ankle
```

### Demo Mode Behaviour
Generates 1–2 synthetic keypoint sets per frame with plausible body proportions and random confidence values. Marked `is_simulated=True`.

### Supplying Real Weights
Download `yolov8n-pose.pt` from the Ultralytics assets repository and place it in `backend/models/`.

---

## 3. Fire/Smoke Detector

**File:** `backend/app/ai/detection/fire_smoke_detector.py`  
**Registry name:** `fire_smoke`

### Purpose
Detect the presence of fire (flame) and smoke using colour-channel analysis. No deep learning weights required.

### Method
**Fire detection:** Converts each frame to HSV colour space and applies a threshold mask for orange-red hues (H: 0–25, S: 120–255, V: 200–255). If the fraction of matching pixels exceeds `flame_area_threshold` (default: 0.2% of frame area), a `FIRE` detection is emitted.

**Smoke detection:** Applies a greyscale-range HSV mask (H: 0–180, S: 0–60, V: 60–220) for greyish regions, then combines the coverage ratio with an inter-frame motion score from frame differencing. If the combined score exceeds `smoke_area_threshold` (default: 1% of frame area), a `SMOKE` detection is emitted.

Confidence is computed proportionally to the detected area ratio.

### Input
BGR numpy array. Requires OpenCV (`cv2`) to be installed.

### Output
`Detection` objects of type `fire` or `smoke`. Metadata includes `area_ratio` and a note: `"preliminary — requires confirmation by dedicated equipment"`.

### Demo Mode
The `demo_mode` flag causes detections to be marked `is_simulated=True` but does not alter the detection logic. This detector works without model files in both real and demo mode.

### Limitations
- Colour-based heuristics produce false positives from sunsets, red lighting, and reflections.
- Smoke detection can be confused by fog, steam, or low-contrast scenes.
- All results are explicitly labelled as *preliminary*. They are decision support, not confirmed fire alarms.

---

## 4. Abandoned Object Detector

**File:** `backend/app/ai/detection/abandoned_object_detector.py`  
**Registry name:** `abandoned_object`

### Purpose
Detect objects that appear stationary for a configurable duration, suggesting they may have been abandoned.

### Method
Uses background subtraction (OpenCV's MOG2 or frame differencing) to identify static foreground regions. Objects tracked as stationary for longer than the stationarity threshold (default: 60 seconds at the sample rate) trigger an `ABANDONED_OBJECT` detection.

### Input
BGR numpy array. Maintains internal state across frames to track object positions over time.

### Output
`Detection` objects of type `abandoned_object`. Metadata includes estimated stationarity duration and bounding box.

### Demo Mode
Generates synthetic stationary-object detections with plausible confidence values. Marked `is_simulated=True`.

---

## 5. Activity Analysers

Activity analysers are higher-level detectors that consume `Detection` outputs from the base detectors and apply temporal reasoning rules to identify complex behaviours.

### 5.1 Fall Analyser

**File:** `backend/app/ai/activity/fall_analyser.py`  
**Registry name:** `fall_analyser`

**Purpose:** Detect when a person has fallen using pose keypoint geometry.

**Method:**
- Consumes `pose` detections.
- Computes the ratio between the vertical distance of hip-to-shoulder keypoints and the full body height.
- Computes floor-level posture score: if shoulder keypoints are near the bottom quarter of the frame, a fall is likely.
- Emits a `fall` detection when both the aspect ratio and posture scores exceed thresholds.

**Output:** `Detection` with type `fall`. Metadata includes `hip_shoulder_ratio`, `floor_proximity_score`, and `posture_assessment`.

**Demo mode:** Randomly generates fall events approximately 10% of the time for simulated pose detections.

---

### 5.2 Fight Analyser

**File:** `backend/app/ai/activity/fight_analyser.py`  
**Registry name:** `fight_analyser`

**Purpose:** Detect physical altercations between multiple people.

**Method:**
- Consumes `person` detections across consecutive frames.
- Tracks bounding-box IoU overlap between pairs of persons.
- Computes inter-frame velocity (centroid displacement between frames).
- When two or more persons exhibit both high overlap (IoU > threshold) and high velocity over multiple consecutive frames, a `fight` detection is emitted.

**Output:** `Detection` with type `fight`. Metadata includes `person_count`, `max_velocity`, `overlap_score`.

**Demo mode:** Generates occasional fight events for multi-person simulated scenes.

---

### 5.3 Loitering Analyser

**File:** `backend/app/ai/activity/loitering_analyser.py`  
**Registry name:** `loitering_analyser`

**Purpose:** Detect persons who remain in a monitored zone beyond the allowed dwell time.

**Method:**
- Consumes `person` detections with track IDs from the object tracker.
- For each tracked person, records the first time they appear in a configured restricted zone's polygon boundary.
- Emits a `loitering` detection when dwell time exceeds the configured threshold (default: 120 seconds).

**Output:** `Detection` with type `loitering`. Metadata includes `track_id`, `zone_id`, `dwell_seconds`.

**Demo mode:** Generates loitering events for zones with simulated person tracks.

---

### 5.4 Crowd Analyser

**File:** `backend/app/ai/activity/crowd_analyser.py`  
**Registry name:** `crowd_analyser`

**Purpose:** Detect abnormal crowd density or sudden crowd movement (surge/panic).

**Method:**
- Maintains a rolling history of person counts per frame.
- **Density alert:** Emits `crowd_density` when count exceeds the configured threshold (default: 15 persons per frame).
- **Movement alert:** Emits `crowd_movement` when the count changes by more than a configurable delta within a short window, indicating a surge or panic event.

**Output:** `Detection` objects with type `crowd_density` or `crowd_movement`. Metadata includes `person_count`, `change_delta`, `window_size`.

**Demo mode:** Varies simulated person counts to trigger both event types periodically.

---

## 6. Object Tracker (SimpleIOUTracker)

**File:** `backend/app/ai/tracking/object_tracker.py`  
**Registry name:** `tracker`

### Purpose
Assign persistent track IDs to detections across consecutive frames, enabling temporal analysis by the activity analysers.

### Method
Intersection over Union (IoU) matching. For each new frame:
1. Compute IoU between all current detections and all active tracks.
2. Use the Hungarian algorithm (or greedy matching) to assign detections to tracks with IoU above the match threshold (default: 0.3).
3. Unmatched detections start new tracks. Tracks with no matching detection for more than `max_age` frames are discarded.

### Output
Modifies `Detection.track_id` in-place on matched detections.

### Configuration
| Parameter | Default | Description |
|---|---|---|
| `iou_threshold` | `0.3` | Minimum IoU to consider a match |
| `max_age` | `30` | Frames before an unmatched track expires |

---

## 7. Threat Classifier

**File:** `backend/app/ai/threat_engine/threat_classifier.py`

### Purpose
Map `Detection` events from all detectors to `IncidentCategory` + `IncidentSeverity` values, deduplicating within a configurable time window to prevent incident spam.

### Classification Rules

| Detection Type | Incident Category | Base Severity |
|---|---|---|
| `fall` | FALL_DETECTED | HIGH |
| `fight` | VIOLENCE | CRITICAL |
| `fire` | FIRE_SMOKE | CRITICAL |
| `smoke` | FIRE_SMOKE | HIGH |
| `abandoned_object` | SUSPICIOUS_OBJECT | HIGH |
| `zone_violation` | INTRUSION | HIGH |
| `loitering` | LOITERING | MEDIUM |
| `crowd_density` | CROWD_ANOMALY | MEDIUM |
| `crowd_movement` | CROWD_ANOMALY | HIGH |
| `person` | OTHER | INFORMATIONAL |
| `erratic_movement` | UNAUTHORIZED_ACCESS | MEDIUM |
| `medical_distress` | FALL_DETECTED | CRITICAL |

### Confidence-Based Severity Escalation

If confidence exceeds these thresholds, severity is escalated to at least the specified tier:

| Confidence | Minimum Severity |
|---|---|
| ≥ 0.90 | CRITICAL |
| ≥ 0.75 | HIGH |
| ≥ 0.60 | MEDIUM |
| ≥ 0.40 | LOW |

The final severity is the maximum of the base rule severity and the confidence-derived severity.

### Deduplication Window
A `(detection_type, camera_id)` combination will not produce a new `ClassificationResult` within `dedup_window_seconds` (default: 60 seconds) of the previous one. This prevents a single incident from generating dozens of duplicate Incident records.

### Output
`ClassificationResult` objects with `category`, `severity`, `title`, `description`, `camera_id`, `location_id`, `detection_confidence`, `detection_data`, and `is_demo`.

---

## 8. Video Pipeline

**File:** `backend/app/ai/pipeline.py`

The `VideoPipeline` class orchestrates the full processing flow for a single video:

```
VideoPipeline.run(video_id, session)
  → open video with OpenCV (VideoCapture)
  → loop over frames at FRAME_SAMPLE_RATE
     → run all registered detectors in sequence
     → pass person detections through SimpleIOUTracker
     → run all activity analysers
     → pass all events through ThreatClassifier.classify()
     → persist Detection records (bulk insert)
     → for each ClassificationResult:
         create_incident() if dedup allows
         dispatch_notification()
     → update Video.processing_progress
  → set Video.processing_status = COMPLETED (or FAILED)
  → store summary in Video.analysis_results
```

---

## 9. Model Registry

The `model_registry` database table tracks all configured AI models. Fields:

| Column | Description |
|---|---|
| `name` | Unique model identifier (e.g. `yolov8n`) |
| `version` | Model version string |
| `model_type` | OBJECT_DETECTION, POSE, ACTION, VLM |
| `file_path` | Absolute path to weights file |
| `is_active` | Whether the model is enabled |
| `is_loaded` | Whether weights are currently in memory |
| `accuracy_metrics` | JSON with mAP, precision, recall |
| `configuration` | JSON with model-specific parameters |

Viewable via `GET /api/admin/model-registry`.

---

## Demo Mode

When `DEMO_MODE=true` (the default) or when model weights cannot be found:

- All detectors return simulated detections marked `is_simulated=True`.
- Simulated incidents are stored with `is_demo=True`.
- The UI displays a persistent **Demo Mode** banner.
- No real external communications are triggered.

Demo mode is safe for testing, demonstrations, and development. Switching to real AI detections requires installing weights and setting `DEMO_MODE=false`.

---

## Installing Real Model Weights

```bash
# Create the models directory
mkdir -p backend/models

# Download YOLOv8 nano weights (requires internet access)
# Option 1: Ultralytics Python CLI
pip install ultralytics
yolo export model=yolov8n.pt
cp yolov8n.pt backend/models/

# Option 2: Direct download
curl -L https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt \
  -o backend/models/yolov8n.pt
curl -L https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n-pose.pt \
  -o backend/models/yolov8n-pose.pt
```

Then update `.env`:
```
DEMO_MODE=false
AI_MODELS_DIR=./models
DETECTION_CONFIDENCE_THRESHOLD=0.65
```

The fire/smoke detector and all activity analysers work without model files in both modes.
