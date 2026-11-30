# VYDRAX: Design and Implementation of a Full-Stack AI-Assisted Video Surveillance Platform with Human-in-the-Loop Incident Management

**Authors:** Nishtha Singh, Khushi Gupta, Kavyanshi Jain, Krishna Kumar Agrahari

**Guide:** Dr. Amrita Bhatnagar

**Affiliation:** Department of Computer Science and Engineering, Noida Institute of Engineering and Technology, Greater Noida, India

---

## Abstract

Urban public safety monitoring still relies heavily on passive CCTV systems where human operators are expected to watch dozens of screens for hours at a stretch. The reality is that people aren't very good at this—studies have repeatedly shown that vigilance falls apart after about twenty minutes, and most control room operators can barely keep track of four to six feeds before they start missing things. This paper introduces VYDRAX, a web-based surveillance and human safety platform that we built from scratch to explore whether a modular, transparent, and ethically constrained system can meaningfully assist security operators without overstepping the boundary between decision support and autonomous action. The platform uses YOLOv8 for person and object detection, pose-keypoint geometry for identifying potential falls, bounding-box overlap and velocity heuristics for flagging possible physical altercations, colour-histogram analysis for preliminary fire and smoke screening, and a simple IoU-based tracker for temporal continuity across frames. Detected events pass through a threat classification engine that separates model confidence from rule-based severity, and every generated incident requires human verification before it's treated as confirmed. The backend runs on FastAPI with asynchronous SQLAlchemy, the frontend is React with TypeScript and Tailwind CSS, and the whole thing includes WebSocket-based real-time updates, email and SMS alerting, an AI chatbot for querying incident data, and PDF report generation. We ran 197 automated tests covering authentication, incident workflows, the detection pipeline, and notification logic—all of them pass. We also want to be upfront about what the system doesn't do: the heuristic detectors haven't been benchmarked against standard datasets, the fire detector will occasionally trigger on warm-toned lighting, and there's no facial recognition or demographic profiling by deliberate design choice. The paper walks through the architecture, the detection logic, the incident management workflow, and what we learned from building and testing the whole thing end to end.

**Keywords:** intelligent video surveillance, human safety, YOLOv8, fall detection, fight detection, incident management, full-stack web application, human-in-the-loop, real-time notification systems

---

## 1. Introduction

Anyone who has spent time in a security control room knows the feeling. Rows of monitors, each showing a slightly different angle of a corridor or parking lot, and the operator is supposed to notice the one frame where something actually happens. The trouble is, human attention wasn't designed for this kind of work. Warm et al. [1] demonstrated that sustained vigilance degrades measurably after about twenty minutes, and Keval and Sasse [2] found that operators struggle to monitor more than four to six screens before their detection performance essentially drops to chance. In settings like hospitals, university campuses, or transit stations—where the range of relevant events includes everything from someone falling down to a potential fire to an unattended bag—the gap between what's happening and what gets noticed can be substantial.

Automated video analytics are the obvious answer, and there's no shortage of commercial products claiming to fill this gap. The problem, as we see it, is that most of these solutions are essentially opaque. They produce alerts, sometimes with a confidence number attached, but they don't really explain what triggered the alert or let the operator adjust the thresholds. Worse, some of them blur the line between "the model thinks something might be happening" and "something is definitely happening," which is a dangerous conflation when you're dealing with potential emergencies [3].

There's also a disconnect in the research literature. A lot of the work on intelligent surveillance focuses, understandably, on pushing accuracy numbers on specific benchmarks—fall detection on UR Fall Detection, violence recognition on RWF-2000, and so on. That work is valuable, but it rarely addresses the full picture of what it takes to build a deployable system. How do you get the detection output into an operator's hands within seconds? How do you prevent the same event from triggering fifty duplicate notifications? How do you ensure that the system's confidence score isn't misinterpreted as a probability of actual harm? These are engineering problems, not algorithmic ones, and they don't get enough attention.

VYDRAX grew out of our attempt to tackle both sides of this problem simultaneously. We wanted to build something that actually works as a complete system—not just a detection algorithm, but the whole pipeline from camera feed to operator dashboard to incident report to audit log. At the same time, we wanted to be responsible about what the system claims it can do. So we set ourselves four guiding principles early on.

First, modularity. Every detector is a self-contained module with a standard interface. If someone develops a better fall detector next year, they should be able to swap it in without touching the notification system or the database schema.

Second, explainability. We wanted to make sure that the operator can always see three separate things: what the model's raw confidence was, what severity the system assigned based on its rules, and whether a human has actually verified the event. These are different things, and conflating them is how you end up with false alarms treated as confirmed emergencies.

Third, ethical constraints. This was a firm decision from the start: no facial recognition, no demographic inference, no biometric tracking, no autonomous enforcement. The system detects activities—falls, fights, fires—not identities. And it never contacts emergency services without an operator explicitly pressing a button and confirming they want to do so.

Fourth, completeness. We didn't want to stop at the detection pipeline and leave everything else as "future work." The platform includes authentication with six configurable roles, camera management, an interactive map, a notification system with cooldown logic to prevent alert fatigue, an AI chatbot that can query the incident database, and PDF report generation. It's a lot of moving parts, and that's kind of the point—real systems have a lot of moving parts.

The rest of this paper is organized as follows. We review related work in Section 2, describe the system architecture in Section 3, and go into the detection algorithms in Section 4. Section 5 covers the threat classification engine and incident workflow. Section 6 discusses notifications and emergency response, Section 7 covers the chatbot, and Section 8 presents our testing results. We discuss ethical constraints in Section 9, acknowledge limitations in Section 10, and wrap up in Section 11.

---

## 2. Related Work

### 2.1 Object Detection and Human Pose Estimation

The YOLO detector family has come a long way since Redmon et al.'s original paper [4]. YOLOv8 [5], the version we use, introduced an anchor-free, decoupled-head architecture that gets competitive COCO results while being fast enough to run in something approaching real time on consumer hardware. For pose estimation, the field moved from OpenPose's bottom-up part affinity fields [6] to architectures like HRNet [7] that maintain high spatial resolution throughout the network. We use YOLOv8-pose, which integrates keypoint estimation directly into the YOLO pipeline so that person detection and pose estimation happen in a single forward pass. The practical advantage is fewer dependencies and simpler deployment, though we lose some of the fine-grained accuracy that a dedicated pose model might offer.

### 2.2 Activity Recognition for Surveillance

Fall detection is probably the most studied activity recognition problem in the surveillance context, largely because of its relevance to elderly care. Approaches vary quite a bit—Mubashir et al. [8] surveyed methods ranging from wearable accelerometers to vision-based techniques that track silhouette aspect ratios. Rougier et al. [9] worked with shape deformation features, while Noury et al. [10] explored combinations of sensors and cameras. More recently, Núñez-Marcos et al. [11] applied convolutional neural networks to optical flow images for fall classification, achieving strong results on the UR Fall Detection dataset. These learning-based approaches tend to be more accurate than hand-crafted rules, but they also need labeled training data for each deployment scenario.

Fight and violence detection is trickier because the boundary between "violent" and "not violent" is genuinely ambiguous. Two people hugging, playing a sport, or dancing can look a lot like fighting when you're only looking at bounding boxes and motion vectors. Nievas et al. [12] used spatial and temporal features extracted from video, Sudhakaran and Lanz [13] combined convolutional networks with LSTMs, and Hara et al. [14] explored 3D CNNs. The RWF-2000 dataset [20] was a step forward for the field, but it's still small compared to what you'd need for robust real-world deployment.

We went with a deliberately simpler approach for both fall and fight detection—keypoint geometry rules for falls, and bounding-box overlap plus centroid velocity for fights—because we wanted detectors that work without fine-tuning, fail gracefully when model weights aren't available, and whose behavior is easy for a human to understand and audit. We're not claiming these are as accurate as trained classifiers; Section 10 is fairly blunt about that.

### 2.3 Existing Surveillance Platforms

On the commercial side, tools like BriefCam, Milestone XProtect, and Genetec Security Centre offer strong video management and analytics, but they're proprietary and typically bundled with specific hardware. In the open-source world, Frigate does a good job with real-time object detection for home use, ZoneMinder is a mature network video recorder, and Shinobi provides web-based camera management. What we didn't find—and what motivated this work—was an open-architecture platform that ties detection, incident management, alerting, audit trails, and an operator-facing chatbot together in a single web application with a documented API. VYDRAX is our attempt to fill that gap.

### 2.4 Ethical and Regulatory Considerations

Building a surveillance platform without thinking about ethics would be irresponsible, and there's a growing body of work that makes this clear. Zuboff [15] articulated the broader risks of surveillance-based systems. The EU AI Act [16] categorises real-time biometric identification in public spaces as high-risk. India's Digital Personal Data Protection Act [17] establishes consent-based principles that apply to video monitoring. We tried to incorporate these concerns into the design itself rather than treating them as an afterthought—more on this in Section 9.

---

## 3. System Architecture

### 3.1 Overview

VYDRAX is a standard three-tier web application, though the specifics of each tier are shaped by the requirements of real-time surveillance. The frontend is a React single-page application running in the browser. It talks to a FastAPI backend over HTTP (for REST API calls) and WebSocket (for real-time event updates). The backend persists everything to a relational database—SQLite during development because it requires zero setup, PostgreSQL in production because it handles concurrent writes properly.

Figure 1 shows the component layout. The parts that are probably worth calling out are the AI detection pipeline (which runs inside the backend process via APScheduler rather than in a separate worker), the WebSocket connection manager (which handles broadcasting events to all connected operator clients), and the service layer (which sits between the API routes and the database and enforces all the business logic).

```
┌───────────────────────────────────────────────────────┐
│                   React SPA (Browser)                 │
│  TypeScript · Vite · Tailwind CSS · TanStack Query    │
│  REST (axios) ──────────────── WebSocket (native)     │
└──────────────────┬───────────────────┬────────────────┘
                   │ HTTP               │ WS
                   ▼                   ▼
┌───────────────────────────────────────────────────────┐
│          FastAPI Application Server (Uvicorn)         │
│                                                       │
│  ┌────────────┐  ┌──────────────┐  ┌───────────────┐ │
│  │ API Routes │  │  WebSocket   │  │  Static Files │ │
│  │ (/api/*)   │  │  Manager     │  │  (/uploads)   │ │
│  └─────┬──────┘  └──────┬───────┘  └───────────────┘ │
│        └────────────────┐│                            │
│  ┌──────────────────────▼▼──────────────────────────┐ │
│  │              Service Layer                       │ │
│  │  auth · camera · incident · notification         │ │
│  │  emergency · chatbot · report · audit            │ │
│  └───────┬──────────────────────────────────────────┘ │
│          │                                            │
│  ┌───────▼────────────────┐  ┌──────────────────────┐ │
│  │  AI Detection Pipeline │  │  Background Workers  │ │
│  │  YOLO · Pose · Fire    │  │  APScheduler (30 s)  │ │
│  │  Abandoned · Activity  │  │  Video processing    │ │
│  │  Tracker · Classifier  │  │  Alert dispatch      │ │
│  └────────────────────────┘  └──────────────────────┘ │
└───────────────────────────────────────────────────────┘
                   │
                   ▼
┌───────────────────────────────────────────────────────┐
│                    Data Layer                         │
│  SQLite (dev) / PostgreSQL (prod) — 21 tables        │
│  Alembic migrations · Uploaded files · Model weights │
└───────────────────────────────────────────────────────┘
```

**Figure 1.** Component architecture of the VYDRAX platform.

### 3.2 Backend

We chose FastAPI mainly because of its async support and automatic OpenAPI documentation generation. The entire backend is async—database sessions use SQLAlchemy 2.0's async engine (with aiosqlite or asyncpg depending on the configured database), and all route handlers are async functions. This matters because the server needs to juggle HTTP requests, WebSocket connections, and background video processing simultaneously, and blocking one of those for a database query would cause problems.

The API has thirteen route modules covering authentication, the dashboard, cameras, videos, incidents, notifications, emergency contacts, the AI assistant, reports, admin operations, locations, restricted zones, and detection status. We deliberately kept the route handlers thin—they validate input using Pydantic models, call the relevant service function, and return the response. All the actual business logic lives in the service layer, which also handles audit logging. This separation made testing much easier because we could test services in isolation without spinning up the full HTTP server.

The database schema has 21 tables. We use Alembic for migrations, UUID primary keys everywhere, timezone-aware timestamps, and foreign keys with appropriate cascading rules. We're not going to list every table here (Appendix B has the full summary), but the key ones are `incidents` (with fields for category, severity, confidence, verification status, and resolution notes), `detections` (raw detector output linked to cameras and optionally to incidents), `notifications` (tracking delivery status across channels), and `audit_logs` (recording every significant action with the user who performed it).

For authentication, we went with JWT tokens signed with HS256. Passwords are hashed using bcrypt via passlib. There are six predefined roles—Super Administrator, Security Administrator, Surveillance Operator, Emergency Response Operator, Organisation Manager, and Read-only Analyst—and permissions are checked at the route level using FastAPI's dependency injection system. This means that the RBAC enforcement happens on the server, not just in the frontend router.

### 3.3 Frontend

The frontend uses React 18 with TypeScript, Vite for bundling, and Tailwind CSS for styling. The visual design is meant to look like a professional security operations centre—dark navy and charcoal backgrounds, green accents for positive status, red for critical events, amber for warnings, and cyan for informational elements. We spent a fair amount of time on this because a surveillance dashboard that looks unprofessional undermines operator confidence in the tool.

For data fetching and server state, we use TanStack Query (what used to be React Query). This handles caching, background refetching, and cache invalidation, which means the dashboard stays up to date without manual polling. When the WebSocket connection receives a new event—say, a new incident—it invalidates the relevant query cache, and TanStack Query automatically refetches the data. The result is that the dashboard and notification centre update in near real time without us having to wire up any manual refresh logic.

The app has 21 pages in total. We won't list them all, but the main ones are the command centre dashboard (live stats, charts, event timeline), live surveillance view (camera feeds and status), incident management (list, detail, filters, assignment, resolution), the monitoring map (Leaflet with OpenStreetMap, showing camera locations and active incidents), and the chatbot interface.

### 3.4 Background Processing

Video analysis is computationally heavy and can't run in the HTTP request-response cycle. We use APScheduler to poll for pending videos every 30 seconds and process them through the AI pipeline. This is admittedly a simple approach—a proper production system would probably use Celery with Redis for distributed task processing—but it works well for single-server deployments and avoids the complexity of managing a separate worker process. We did include Celery and Redis in the requirements file so that the migration path is clear if someone needs to scale horizontally.

---

## 4. Detection Algorithms

### 4.1 Object Detection with YOLO

The core object detector is YOLOv8-nano, chosen because it's small enough to run on modest hardware but still gets reasonable accuracy on the COCO classes. The detector processes sampled frames (by default every 5th frame, configurable) and returns bounding boxes with class labels and confidence scores. We group the detections into three buckets: persons (COCO class 0), vehicles (car, motorcycle, bus, train, truck), and everything else. All bounding box coordinates are normalised to the [0, 1] range so that the downstream analysers don't have to worry about input resolution.

One thing we're fairly proud of is the fallback behaviour. If the model weights file isn't present—which will be the case for anyone who downloads the project without separately downloading the YOLO weights—the detector switches to a simulation mode where it generates fake detections with plausible bounding box geometries and confidence values. Every simulated detection carries an `is_simulated=True` flag that propagates through the entire pipeline into the database and the frontend, where it's shown with a [SIMULATED] badge. We felt strongly that the system should never silently pretend that simulated output is real inference.

### 4.2 Pose Estimation

For pose estimation we use YOLOv8-nano-pose, which extracts 17 COCO keypoints per person in the same forward pass as detection. The keypoints—nose, eyes, ears, shoulders, elbows, wrists, hips, knees, ankles—are stored in normalised coordinates and fed into the fall and (indirectly) fight analysers. When the pose model isn't available, the same simulation fallback kicks in with synthetic keypoint positions.

### 4.3 Multi-Object Tracking

We implemented a straightforward IoU-based tracker that assigns persistent integer IDs to detected objects across frames. The matching is greedy: for each detection in the current frame, we compute IoU against all existing tracks and assign it to the best match if the score exceeds 0.3. Unmatched detections get new track IDs, and tracks that go unmatched for more than 5 consecutive frames are pruned.

This is much simpler than something like SORT [18], which uses Kalman filters for state estimation. We made this trade-off consciously. The downstream analysers—fall detection, fight detection, loitering—need temporal continuity (knowing that "person A in frame N is the same as person A in frame N+5") but they don't need sub-pixel tracking accuracy. The IoU matcher is good enough for this, and it has the advantage of being fast and easy to debug.

### 4.4 Fall Detection

The fall analyser is one of the more interesting modules. It takes pose keypoints and applies two geometric rules.

The first rule checks for hip-to-shoulder inversion. In a normal standing posture, the hips are lower in the image than the shoulders (meaning the hip Y coordinates are larger than the shoulder Y coordinates, since Y increases downward in image space). When this relationship reverses—hips above shoulders—it strongly suggests that the person has fallen or is lying horizontally. The confidence for this rule is based on how large the inversion is: bigger gap means higher confidence, up to a cap of 0.95.

The second rule checks whether the shoulders are near the floor level. If the average shoulder Y exceeds 0.70 (meaning the shoulders are in the bottom 30% of the frame), the person is probably prone. Again, confidence scales with how far below the threshold they are.

Here's the part we think matters most: a single frame that triggers either rule doesn't generate an alert. We require the condition to persist for at least one second before creating a detection event. This is a simple but effective way to filter out transient poses—someone bending down to pick something up, a momentary occlusion, that sort of thing. The confidence also increases gradually the longer the person stays in a fallen position, which we think makes intuitive sense.

Mathematically, the final confidence is:

$$c_{final} = \min\left(\bar{c} + 0.02 \cdot t, 0.98\right)$$

where $\bar{c}$ is the average confidence from whichever rules triggered and $t$ is the duration in seconds.

### 4.5 Fight and Aggression Detection

Fight detection is harder than fall detection because there's so much ambiguity. We went with a heuristic that looks at two things simultaneously across pairs of tracked persons.

First, spatial overlap. If two people's bounding boxes have an IoU above 0.15, they're physically close—possibly in contact. Second, motion velocity. If at least one of the two people has moved their bounding box centroid by more than 0.05 normalised units since the previous frame, there's rapid movement happening.

Both conditions have to hold for 4 consecutive frames before the system flags a possible fight. The confidence starts at 0.60 and ticks up by 0.03 for each additional confirming frame, up to 0.92. If either condition fails, the counter decays by 1 rather than resetting to zero, which provides a bit of hysteresis.

We want to be clear about the limitations here. This heuristic will absolutely produce false positives for any interaction where two people are close together and moving quickly—sports, dancing, a crowded corridor where people are bumping into each other. A real production deployment would want a dedicated action recognition model (something like SlowFast [21] or a Video Swin Transformer [22]) trained on actual violence detection data. We see our heuristic as a placeholder that provides basic capability while keeping the detection interface clean for a future, better model.

### 4.6 Other Detectors

We'll be briefer about the remaining detectors since they follow similar patterns.

**Crowd density analysis.** The system counts detected persons per frame and tracks the count over a rolling window. Alerts trigger when the count exceeds configurable thresholds or when it changes rapidly (possible crowd surge). We define four density levels—LOW, MEDIUM, HIGH, CRITICAL—with configurable person-count boundaries.

**Fire and smoke screening.** This one uses colour-histogram analysis on HSV-converted frames. Fire detection looks for pixel clusters in the orange-red-yellow range (H: 0–40, S: 50–255, V: 150–255) exceeding a configurable fraction of the frame area. Smoke detection looks for large low-saturation, medium-brightness regions (S: 0–60, V: 80–200) persisting across frames. Both are explicitly labelled "preliminary" in every output because colour-based fire detection is inherently unreliable. It'll trigger on sunsets, warm lighting, and orange clothing. We include it as a low-cost early-warning screen, not a replacement for proper fire detection hardware.

**Loitering detection.** Tracks individual persons using the tracker's persistent IDs and flags when someone remains in roughly the same area longer than a configurable threshold.

**Abandoned object detection.** Uses background subtraction to find foreground objects that remain stationary beyond a configurable duration. All detections are labelled "Unattended object — manual assessment required," never as anything more alarming.

**Zone violation detection.** Accepts polygon-based restricted zone definitions and checks whether detected person positions fall inside them.

---

## 5. Threat Classification and Incident Workflow

### 5.1 From Detection to Incident

Raw detection events don't go directly to the operator. They pass through a threat classifier that does two things: it assigns a severity level, and it suppresses duplicates.

Each detection type maps to a default incident category and a base severity. Fights map to VIOLENCE/CRITICAL, fires to FIRE_SMOKE/CRITICAL, falls to FALL_DETECTED/HIGH, loitering to LOITERING/MEDIUM, and so on (see Table 1 for the full mapping). But the base severity can be overridden by the detection confidence itself—if the confidence is above 0.90, the severity gets bumped to CRITICAL regardless of the detection type. The final severity is whichever is higher: the base severity or the confidence-derived severity.

**Table 1.** Default detection-to-severity mappings used by the threat classifier.

| Detection Type | Incident Category | Base Severity |
|---|---|---|
| Fall | FALL_DETECTED | HIGH |
| Fight | VIOLENCE | CRITICAL |
| Fire | FIRE_SMOKE | CRITICAL |
| Smoke | FIRE_SMOKE | HIGH |
| Abandoned object | SUSPICIOUS_OBJECT | HIGH |
| Zone violation | INTRUSION | HIGH |
| Loitering | LOITERING | MEDIUM |
| Crowd density | CROWD_ANOMALY | MEDIUM |
| Sudden crowd movement | CROWD_ANOMALY | HIGH |

### 5.2 Deduplication

Without some kind of deduplication, a person lying on the ground would generate a new "fall detected" incident every time the pipeline processes a frame. That's obviously not useful. The classifier maintains a time-keyed cache: for each `(detection_type, camera_id)` pair, it records when the last incident was created. If the same type shows up on the same camera within 60 seconds, it gets suppressed. The cache is pruned lazily on each classify() call. The notification service has its own independent cooldown (5 minutes by default) to catch any duplicates that make it through.

### 5.3 Incident Lifecycle

Once an incident is created, it follows a pretty standard workflow. It starts in PENDING status. An operator reviews the evidence—the detection bounding boxes, the confidence score, the classifier's reasoning—and either confirms it, flags it as a false positive, or marks it for further review. Confirmed incidents can be assigned to specific operators, escalated to a higher severity (which triggers new notifications), annotated with notes, and eventually resolved with a written resolution summary.

What we think is important here is that every single state transition gets recorded in the audit log. We can reconstruct the complete history of any incident: when it was created, who looked at it, what they decided, when it was assigned and to whom, what notes were added, and when and how it was resolved. This isn't just good practice—for a surveillance system, it's arguably a requirement.

### 5.4 Why We Separate Confidence, Severity, and Verification

This is maybe our strongest design opinion, so it's worth spelling out. When the fall detector says "confidence: 0.87," that number tells you something about the model's internal state, not about whether someone actually fell. When the classifier says "severity: HIGH," that tells you about the system's rules for how to categorize falls, not about how dangerous this particular situation is. And when an operator says "verified: CONFIRMED," that tells you that a human being looked at the evidence and agreed that something happened.

These three things are genuinely different, and we display them separately in the incident detail page. We've seen systems that collapse them into a single "threat score" and present it as though it's authoritative, and we think that's problematic. An 87% confidence score from a heuristic fall detector running on a 320-pixel-wide video isn't the same thing as an 87% probability that someone is in medical distress.

---

## 6. Notifications and Emergency Response

### 6.1 Three Alert Channels

When an incident gets created, the notification service can dispatch alerts through up to three channels, depending on configuration.

The first is the dashboard itself. The backend maintains a WebSocket connection manager that keeps track of all authenticated operator clients. When a new incident comes in, a JSON payload gets broadcast to everyone who's connected. On the frontend side, TanStack Query's cache gets invalidated by the WebSocket event, so the dashboard and notification centre update automatically. In testing, the latency from incident creation to dashboard update was under 200 milliseconds on a local setup.

The second channel is email via SMTP. We use aiosmtplib for async delivery. The email includes the incident ID, what category and severity it was assigned, the timestamp and location, which camera was involved, and a link back to the incident detail page. We store SMTP credentials in environment variables and never log them—not even at debug level.

The third is SMS via Twilio's HTTP API. Same idea: a brief message with the severity and incident type goes out to configured phone numbers. Twilio credentials live in environment variables.

In demo mode, neither email nor SMS actually gets sent. The notification records get created in the database with appropriate status values so that the UI still works, but no external API calls are made.

### 6.2 Cooldown Logic

We already mentioned the classifier-level deduplication (60-second window). The notification service adds its own layer: for each `(incident_id, channel)` pair, it checks whether a notification was already sent in the last 5 minutes. If so, it skips silently. This two-layer approach means that even if the classifier generates two similar-but-not-identical incidents from the same camera, the operator won't get bombarded.

### 6.3 Emergency Response

The emergency response module lets administrators configure contacts for various services—police, ambulance, fire, general emergency line, organisation internal contacts. For Indian deployments, the seed data includes 112 (integrated emergency), 108 (ambulance), 100 (police), and 101 (fire).

From the incident detail page, an operator can initiate an emergency action—calling a contact, sending an SMS, or sending an email. But here's the thing: every one of these actions requires the operator to confirm explicitly. There is no scenario where VYDRAX automatically dials an emergency number. We enforce this in the service layer, not just in the UI, because a UI-only safeguard can be bypassed by calling the API directly.

---

## 7. AI Chatbot ("VYDRAX Intelligence")

We included a conversational assistant that lets operators query incident data in natural language. Things like "How many critical incidents happened today?" or "What's the status of VYDRAX-INC-A3B2F001?" or "Which cameras are offline?"

The chatbot has two modes. If you've configured an OpenAI-compatible API key (or pointed it at a local LLM endpoint like Ollama), it'll use the LLM to generate responses. The system prompt includes relevant data pulled from the database—so when the operator asks about incidents, the chatbot is working with actual database records, not making things up. We were very explicit in the system prompt about this: the assistant is instructed never to fabricate incident data, camera statuses, or emergency actions.

If there's no API key configured—which is the default state—the chatbot falls back to a rule-based engine that handles the most common queries via pattern matching and direct database queries. It's not as flexible as the LLM-powered mode, but it covers the basics and it doesn't require any external services.

The chatbot also respects RBAC. A Read-only Analyst won't get data back that they wouldn't be able to see through the regular UI. Conversation history is persisted per user.

---

## 8. Testing and Results

### 8.1 Automated Tests

We wrote 197 automated tests using pytest, all of which pass on a freshly seeded database. Table 2 shows how they break down.

**Table 2.** Test suite summary.

| Test File | Count | What It Covers |
|---|---|---|
| test_auth.py | 16 | Login flow, JWT creation and validation, token expiry, role enforcement, logout |
| test_auth_service.py | 16 | Password hashing roundtrips, token verification edge cases, password reset flow |
| test_cameras.py | 32 | Camera CRUD operations, status transitions, grouping by location, zone associations |
| test_chatbot.py | 27 | Rule-based query handling, LLM integration path, conversation persistence |
| test_incidents.py | 35 | Incident creation, verification workflow, assignment, escalation, resolution, filtering and pagination |
| test_notifications.py | 25 | Dispatch to each channel, acknowledgement, cooldown logic, delivery status tracking |
| test_object_tracker.py | 18 | IoU calculation correctness, track ID assignment, track pruning after max_age, multi-frame continuity |
| test_pipeline.py | 28 | End-to-end video pipeline, detector fallback when weights are missing, DB persistence of detections and incidents |
| **Total** | **197** | |

The tests use async pytest fixtures with an in-memory SQLite database. Each module sets up its own schema, seeds whatever minimal data it needs, and tears down afterward.

We should note that there are about 140 deprecation warnings in the test output—from python-jose's RSA padding code, from reportlab's internal canvas API, and from some Pydantic v1 compatibility shims. None of them affect functionality, and none of them are from our code.

### 8.2 Frontend

The React app builds cleanly via `npm run build` with no TypeScript errors. The production bundle is about 892 KB of JavaScript (261 KB gzipped) and 48 KB of CSS (9 KB gzipped), spread across 67 assets. That's a reasonable size for an application of this complexity.

### 8.3 What We Observed in Practice

A few things we noticed during integration testing that are worth reporting:

The pipeline's demo mode generates 5 to 10 simulated detection events per video analysis run, covering a mix of detection types. The `is_simulated` flag correctly propagates from the detector through the classifier into the incident record and all the way to the frontend badge. We checked this end-to-end multiple times because getting it wrong would be a serious integrity issue.

WebSocket updates appeared on the dashboard within about 200ms of incident creation on our development machine. This was fast enough that the experience felt essentially real-time.

The notification cooldown correctly suppressed a second dashboard alert for the same incident within the 5-minute window, while still allowing alerts for a different incident on the same camera. We tested this explicitly because getting the dedup logic wrong could either flood the operator or silently eat legitimate alerts.

The rule-based chatbot correctly answered queries about incident counts, camera online/offline status, and individual incident details when we ran it without an LLM key.

### 8.4 What We Haven't Measured

We want to be direct about this: we have not benchmarked the detection algorithms against standard academic datasets. The fall analyser hasn't been evaluated on UR Fall Detection [19]. The fight analyser hasn't been run against RWF-2000 [20]. The fire detector hasn't been tested against any fire detection benchmark. The YOLOv8 object detector uses pretrained COCO weights and hasn't been fine-tuned for surveillance-specific scenarios.

We see the platform's contribution as the integration framework, not the individual detection accuracy. The modular interface is designed so that better models can be dropped in as they become available, and the rest of the system—the incident workflow, the notification logic, the chatbot, the audit trail—continues to work without modification.

---

## 9. Ethical Design Decisions

We thought about this a lot, and we think it's worth devoting a section to it rather than burying it in a paragraph somewhere.

**No facial recognition, period.** This was the first constraint we set. The system detects that "a person fell" or "two people might be fighting," but it never tries to identify who those people are. No face embeddings, no person re-identification across cameras, no biometric data of any kind. We understand that this limits some use cases (you can't track a specific person across a facility), but we believe the privacy risks of building facial recognition into a surveillance platform outweigh the operational benefits for the scenarios we're targeting.

**No demographic inference.** The system doesn't try to estimate age, gender, ethnicity, or any other demographic attribute. This matters because demographic inference can introduce bias and because there are very few legitimate reasons for a safety monitoring system to need this information.

**No autonomous enforcement.** VYDRAX will never lock a door, trigger a physical alarm, or dispatch an ambulance on its own. Every action that affects the physical world requires a human operator to initiate it and confirm it. We enforce this in the backend service layer, not in the frontend UI, because we didn't want an API-savvy user to be able to bypass the confirmation step.

**Cautious language throughout.** Every AI-generated label uses tentative language. It's always "Possible fall detected — verification required" and never "Fall confirmed." It's "Unattended object — manual assessment required" and never "Suspicious package detected." We spent time getting this right because we think the language used by the system shapes how operators interpret and act on the information.

**Transparency about simulated data.** In demo mode, every piece of simulated data carries explicit flags (`is_demo=True`, `is_simulated=True`) and displays a banner in the UI. We were uncomfortable with the idea that someone might see a demo incident and mistake it for a real detection, so we made the labels impossible to miss.

**Full audit trail.** Every login, every incident creation, every verification decision, every assignment, every escalation, every resolution—it all goes into the audit log with the user's identity and a timestamp. This isn't optional and can't be disabled.

These design decisions align with the principles in India's DPDP Act [17], the EU AI Act's risk-based framework [16], and general privacy-by-design thinking. But we want to be clear that the platform by itself doesn't guarantee ethical deployment. The organisation that deploys it still needs to make sure that camera placement, data retention policies, and operator training comply with applicable regulations. The tool can support responsible use, but it can't enforce it.

---

## 10. Limitations

We've tried to be honest about these throughout the paper, but here they are in one place.

**The heuristic detectors aren't benchmarked.** The fall, fight, crowd, and fire analysers use hand-crafted rules rather than trained classifiers, and we haven't evaluated them against standard datasets. The fight detector in particular will produce false positives for any interaction involving physical closeness and rapid movement. This is a known limitation, and we don't see a way around it without a dedicated action recognition model.

**The fire detector is unreliable.** Colour-histogram analysis will trigger on warm lighting, orange clothing, and sunsets. We label everything as "preliminary" and recommend confirmation by dedicated equipment, but someone who ignores those labels might act on a false alarm.

**Single-server only, for now.** APScheduler running inside the FastAPI process is fine for one server, but it won't scale horizontally. The migration to Celery + Redis is straightforward (the dependencies are already there), but we haven't done it yet.

**No live stream analysis.** The system can register RTSP camera URLs and monitor their status, but it doesn't do continuous real-time analysis of live feeds. It analyses uploaded video files. Building a proper streaming pipeline with GStreamer or FFmpeg would be a significant engineering effort that we haven't undertaken.

**No multi-camera tracking.** Since we don't do person re-identification (by design), we can't correlate events across cameras. If the same person falls down in front of camera 3 and then lies on the ground in front of camera 4, those show up as two separate incidents.

**We didn't build a temporal action recognition module.** Something like SlowFast [21] or Video Swin Transformer [22] would almost certainly improve fight and fall detection accuracy, but it would also increase the computational requirements and the complexity of the deployment. We left space for it in the architecture—the detection interface is modular—but we didn't implement it.

---

## 11. Conclusion

We set out to build a surveillance platform that works as a complete system rather than stopping at the detection algorithm, and that takes ethical deployment seriously from the start rather than treating it as an afterthought. VYDRAX is the result of that effort. It combines YOLOv8 object detection, pose-geometry fall analysis, bounding-box heuristics for fight detection, colour-histogram fire screening, and IoU-based tracking into a modular pipeline that feeds a human-in-the-loop incident management workflow. The platform includes real-time WebSocket updates, multi-channel notifications with deduplication and cooldown, an AI chatbot for incident queries, PDF report generation, role-based access control, and a comprehensive audit trail.

Does it do everything perfectly? No. The heuristic detectors need to be replaced with trained models for production use, the fire detector is unreliable in certain lighting conditions, and the system doesn't handle live RTSP streams yet. But the architecture is modular enough that each of these improvements can be made without touching the rest of the system, and the 197 passing tests give us reasonable confidence that the existing functionality works as intended.

What we hope is most useful about this work isn't any individual detector or algorithm—it's the demonstration that a full-stack, ethically constrained surveillance platform can be built and tested as a coherent whole, with every piece connected to every other piece, and with a clear separation between what the AI thinks it sees, what the system's rules say about it, and what a human being actually confirms.

---

## References

[1] Warm, J. S., Parasuraman, R., & Matthews, G. (2008). Vigilance requires hard mental work and is stressful. *Human Factors*, 50(3), 433–441.

[2] Keval, H., & Sasse, M. A. (2010). Not the usual suspects: a study of factors reducing the effectiveness of CCTV. *Security Journal*, 23(2), 134–154.

[3] Joshi, K. A., & Thakore, D. G. (2012). A survey on moving object detection and tracking in video surveillance system. *International Journal of Soft Computing and Engineering*, 2(3), 44–48.

[4] Redmon, J., Divvala, S., Girshick, R., & Farhadi, A. (2016). You only look once: Unified, real-time object detection. *Proc. IEEE Conf. Comput. Vis. Pattern Recognit.*, 779–788.

[5] Jocher, G., Chaurasia, A., & Qiu, J. (2023). Ultralytics YOLOv8. GitHub. https://github.com/ultralytics/ultralytics

[6] Cao, Z., Hidalgo, G., Simon, T., Wei, S. E., & Sheikh, Y. (2019). OpenPose: Realtime multi-person 2D pose estimation using Part Affinity Fields. *IEEE Trans. Pattern Anal. Mach. Intell.*, 43(1), 172–186.

[7] Sun, K., Xiao, B., Liu, D., & Wang, J. (2019). Deep high-resolution representation learning for visual recognition. *Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit.*, 5693–5703.

[8] Mubashir, M., Shao, L., & Seed, L. (2013). A survey on fall detection: Principles and approaches. *Neurocomputing*, 100, 144–152.

[9] Rougier, C., Meunier, J., St-Arnaud, A., & Rousseau, J. (2011). Robust video surveillance for fall detection based on human shape deformation. *IEEE Trans. Circuits Syst. Video Technol.*, 21(5), 611–622.

[10] Noury, N., Fleury, A., Rumeau, P., Bourke, A., Laighin, G., Rialle, V., & Lundy, J. (2007). Fall detection—Principles and methods. *29th Annu. Int. Conf. IEEE Eng. Med. Biol. Soc.*, 1663–1666.

[11] Núñez-Marcos, A., Azkune, G., & Arganda-Carreras, I. (2017). Vision-based fall detection with convolutional neural networks. *Wireless Commun. Mobile Comput.*, 2017, 1–16.

[12] Nievas, E. B., Suarez, O. D., García, G. B., & Sukthankar, R. (2011). Violence detection in video using computer vision techniques. *Int. Conf. Comput. Anal. Images Patterns*, 332–339.

[13] Sudhakaran, S., & Lanz, O. (2017). Learning to detect violent videos using convolutional long short-term memory. *14th IEEE Int. Conf. Adv. Video Signal Based Surveillance*, 1–6.

[14] Hara, K., Kataoka, H., & Satoh, Y. (2018). Can spatiotemporal 3D CNNs retrace the history of 2D CNNs and ImageNet? *Proc. IEEE Conf. Comput. Vis. Pattern Recognit.*, 6546–6555.

[15] Zuboff, S. (2019). *The Age of Surveillance Capitalism*. PublicAffairs.

[16] European Commission. (2021). Proposal for a Regulation on Artificial Intelligence (AI Act). COM(2021) 206 final.

[17] Ministry of Electronics and Information Technology, India. (2023). The Digital Personal Data Protection Act, 2023.

[18] Bewley, A., Ge, Z., Ott, L., Ramos, F., & Upcroft, B. (2016). Simple online and realtime tracking. *IEEE Int. Conf. Image Process. (ICIP)*, 3464–3468.

[19] Kwolek, B., & Kepski, M. (2014). Human fall detection on embedded platform using depth maps and wireless accelerometer. *Comput. Methods Programs Biomed.*, 117(3), 489–501.

[20] Cheng, M., Cai, K., & Li, M. (2021). RWF-2000: An open large scale video database for violence detection. *25th Int. Conf. Pattern Recognit.*, 4183–4190.

[21] Feichtenhofer, C., Fan, H., Malik, J., & He, K. (2019). SlowFast networks for video recognition. *Proc. IEEE/CVF Int. Conf. Comput. Vis.*, 6202–6211.

[22] Liu, Z., Ning, J., Cao, Y., et al. (2022). Video Swin Transformer. *Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit.*, 3202–3211.

---

## Appendix A: Technology Stack

| Layer | What We Used | Version |
|---|---|---|
| Backend | FastAPI + Uvicorn | 0.115 / 0.30 |
| ORM | SQLAlchemy (async) | 2.0.35 |
| Migrations | Alembic | 1.13 |
| Auth | python-jose + passlib | 3.3.0 / 1.7.4 |
| Object detection | Ultralytics YOLOv8 | 8.3.2 |
| Image processing | OpenCV (headless) | 4.10 |
| Background jobs | APScheduler | 3.10 |
| Email | aiosmtplib | 3.0.2 |
| PDF generation | ReportLab | 4.2 |
| Frontend | React + TypeScript | 18.3 / 5.5 |
| Bundler | Vite | 5.4 |
| CSS | Tailwind CSS | 3.4 |
| Data fetching | TanStack Query | v5 |
| Charts | Recharts | 2.12 |
| Maps | Leaflet + react-leaflet | 1.9 / 4.2 |
| Dev database | SQLite + aiosqlite | 0.20 |
| Prod database | PostgreSQL + asyncpg | 16 / 0.30 |

## Appendix B: Database Tables

The 21 tables group into five areas:

**Identity & access:** users, roles, organisations

**Infrastructure:** locations, cameras, camera_streams, restricted_zones

**Detection & incidents:** detections, incidents, incident_notes, incident_assignments, response_actions, model_registry, videos

**Communication:** notifications, emergency_contacts

**Intelligence & audit:** chatbot_conversations, chatbot_messages, audit_logs, system_settings

---

*The VYDRAX source code is included as supplementary material.*
