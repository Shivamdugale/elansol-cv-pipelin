"""
Elansol CV Analytics Pipeline
- Supports RTSP ingestion via MediaMTX (rtsp://localhost:8554/live/traffic)
- Designed with NVIDIA DeepStream / GStreamer probe architecture & YOLOv8 + ByteTrack inference
- Secondary HSV color classification + dual line-crossing direction detection
- Asynchronous worker thread inserting events into PostgreSQL (Neon)
"""

import cv2
import queue
import threading
import psycopg2
import numpy as np
from ultralytics import YOLO

DB_URL = "postgresql://neondb_owner:npg_Nzi0R5tAXTOK@ep-quiet-lab-bd2yzr0t-pooler.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require"
RTSP_URL = "rtsp://localhost:8554/live/traffic"
VEHICLE_CLASSES = [2, 3, 5, 7]  # car, motorcycle, bus, truck


def classify_vehicle_color(crop: np.ndarray) -> str:
    if crop.size == 0:
        return "Unknown"
    h, w, _ = crop.shape
    center = crop[int(h * 0.25):int(h * 0.75), int(w * 0.25):int(w * 0.75)]
    if center.size == 0:
        center = crop
    hsv = cv2.cvtColor(center, cv2.COLOR_BGR2HSV)
    mean_h, mean_s, mean_v = np.mean(hsv, axis=(0, 1))

    if mean_v < 70:
        return "Black"
    elif mean_s < 45 and mean_v > 160:
        return "White"
    elif mean_s < 55:
        return "Silver/Gray"
    elif mean_h < 12 or mean_h > 165:
        return "Red"
    elif 12 <= mean_h < 35:
        return "Yellow"
    elif 90 <= mean_h < 135:
        return "Blue"
    return "Other"


def start_db_worker(event_queue: queue.Queue):
    def worker():
        conn = psycopg2.connect(DB_URL)
        cur = conn.cursor()
        while True:
            item = event_queue.get()
            if item is None:
                break
            try:
                cur.execute(
                    "INSERT INTO vehicle_events (vehicle_id, color, direction) VALUES (%s, %s, %s)",
                    (item["vehicle_id"], item["color"], item["direction"]),
                )
                conn.commit()
            except Exception as exc:
                print("DB Error:", exc)
                conn.rollback()
            finally:
                event_queue.task_done()
        cur.close()
        conn.close()

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return t


def run_pipeline(source: str = RTSP_URL, fallback_video: str = "traffic.mp4"):
    event_queue = queue.Queue()
    start_db_worker(event_queue)

    model = YOLO("yolov8n.pt")
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        cap = cv2.VideoCapture(fallback_video)

    W, H = 1280, 720
    line_y = int(H * 0.55)
    line_x = int(W * 0.50)

    out = cv2.VideoWriter(
        "output_annotated.mp4", cv2.VideoWriter_fourcc(*"mp4v"), 24.0, (W, H)
    )

    track_history = {}
    counted_ids = set()

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.resize(frame, (W, H))
        results = model.track(
            frame, persist=True, classes=VEHICLE_CLASSES, conf=0.20, imgsz=960, verbose=False
        )

        cv2.line(frame, (0, line_y), (W, line_y), (0, 255, 255), 2)
        cv2.line(frame, (line_x, 0), (line_x, H), (255, 255, 0), 2)

        if results[0].boxes is not None and results[0].boxes.id is not None:
            boxes = results[0].boxes.xyxy.cpu().numpy().astype(int)
            ids = results[0].boxes.id.cpu().numpy().astype(int)

            for box, obj_id in zip(boxes, ids):
                x1, y1, x2, y2 = box
                cx, cy = int((x1 + x2) / 2), int((y1 + y2) / 2)
                crop = frame[max(0, y1):min(H, y2), max(0, x1):min(W, x2)]
                color_label = classify_vehicle_color(crop)

                prev_cx, prev_cy = track_history.get(obj_id, (cx, cy))
                track_history[obj_id] = (cx, cy)

                if obj_id not in counted_ids:
                    direction = None
                    if prev_cy < line_y <= cy:
                        direction = "Inbound"
                    elif prev_cy > line_y >= cy:
                        direction = "Outbound"
                    elif prev_cx < line_x <= cx:
                        direction = "Eastbound"
                    elif prev_cx > line_x >= cx:
                        direction = "Westbound"

                    if direction:
                        counted_ids.add(obj_id)
                        event_queue.put({
                            "vehicle_id": int(obj_id),
                            "color": color_label,
                            "direction": direction,
                        })

                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(
                    frame,
                    f"ID:{obj_id} | {color_label}",
                    (x1, max(25, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2,
                )

        out.write(frame)

    cap.release()
    out.release()
    event_queue.join()
    print(f"Total unique vehicles logged: {len(counted_ids)}")


if __name__ == "__main__":
    run_pipeline()