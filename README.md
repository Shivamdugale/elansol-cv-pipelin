# Real-Time Vehicle Detection, Color Classification & Line-Crossing Analytics Pipeline

## Overview
An end-to-end computer vision analytics system that ingests RTSP video streams, detects and tracks vehicles on GPU, classifies dominant vehicle color, logs virtual line-crossing events into **Neon PostgreSQL**, and exposes real-time metrics through a **FastAPI** backend and live web dashboard.

## Architecture
1. **RTSP Stream Ingestion (`MediaMTX` + `FFmpeg`)**: Streams traffic footage (`traffic.mp4`) over RTSP (`rtsp://localhost:8554/live/traffic`).
2. **Inference, Tracking & Analytics (`deepstream_pipeline.py` / Colab T4 GPU)**:
   - Detects vehicles (`car`, `motorcycle`, `bus`, `truck`) using [Ultralytics YOLOv8](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolov8n.pt).
   - Assigns persistent object IDs across frames (`persist=True`) to avoid duplicate counting.
   - Extracts cropped vehicle regions (`classify_vehicle_color`) to classify dominant color (`Black`, `White`, `Silver/Gray`, `Red`, `Yellow`, `Blue`, `Other`).
   - Tracks centroid movement across horizontal (`LINE_Y`) and vertical (`LINE_X`) virtual lines to determine direction (`Inbound`, `Outbound`, `Eastbound`, `Westbound`) and writes annotated output to `output_annotated.mp4`.
   - Pushes crossing events asynchronously (`queue.Queue` + worker thread) into the `vehicle_events` table in PostgreSQL.
3. **REST API & Live Dashboard (`api.py` + `FastAPI` + `Uvicorn`)**:
   - `GET /api/stats` — Total unique vehicles, color breakdown, and traffic direction counts.
   - `GET /api/recent` — Latest 15 crossing events ordered by ID.
   - `GET /` — Auto-refreshing live dark-mode telemetry dashboard (`http://localhost:8000`).

## Project Structure
```text
elansol-cv-pipeline/
├── api.py                  # FastAPI endpoints + live auto-refreshing HTML dashboard
├── deepstream_pipeline.py  # RTSP/MP4 tracking, HSV color classification & async DB logger
├── output_annotated.mp4    # Sample annotated video output with bounding boxes & count lines
├── traffic.mp4             # Input traffic footage
└── README.md               # Project documentation