import sys
import time
from pathlib import Path
import torch

import cv2

from camera import create_camera
from face_detection import DEFAULT_MODEL_PATH, FaceDetection, FaceDetector
from face_recognition import DEFAULT_FACES_DIR, FaceMatch, FaceRecognizer
from upload_face import upload_face, validate_user_name


UPLOAD_DURATION = 5
WINDOW_SIZE = (640, 480)
RECOGNIZE_THRESHOLD = .65
HEADLESS = False
BACKEND = "opencv" # Can be "opencv", "picamera2", or "auto"
CAMERA_INDEX = 0 # Must be 0, if "opencv"
DETECTION_THRESHOLD = .5
PRE_TRAINED = "vggface2" # vggface2 or casia-webface
FACES_DIRECTORY = "face_id/faces"
DETECT_MODEL = "face_id/models/yolov8n-face.pt"
CAPTURE_INTERVAL = .2


def get_default_device() -> str:
    """Select the best available inference device (MPS on Apple Silicon, CUDA, or CPU)."""
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


DEVICE = get_default_device()


def _crop_face(frame, detection: FaceDetection):
    """Safely crop the detected face bounding box from a BGR frame."""
    height, width = frame.shape[:2]
    x1, y1, x2, y2 = detection.bbox
    x1 = max(0, min(x1, width))
    y1 = max(0, min(y1, height))
    x2 = max(0, min(x2, width))
    y2 = max(0, min(y2, height))
    if x2 <= x1 or y2 <= y1:
        return None
    return frame[y1:y2, x1:x2]


def _draw_recognition(frame, detection: FaceDetection, match: FaceMatch) -> None:
    """Draw a face bounding box labeled 'matched' (green) or 'unknown' (red)."""
    x1, y1, x2, y2 = detection.bbox
    color = (0, 255, 0) if match.matched else (0, 0, 255)
    text = f"{match.status} {match.similarity:.2f}"

    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

    (text_w, text_h), baseline = cv2.getTextSize(
        text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
    )
    label_y = max(y1, text_h + baseline + 6)
    cv2.rectangle(
        frame,
        (x1, label_y - text_h - baseline - 6),
        (x1 + text_w + 6, label_y),
        color,
        cv2.FILLED,
    )
    cv2.putText(
        frame,
        text,
        (x1 + 3, label_y - baseline - 3),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 0, 0) if match.matched else (255, 255, 255),
        2,
        cv2.LINE_AA,
    )


def run_camera(
    detector: FaceDetector,
    recognizer: FaceRecognizer,
    window_name: str = "Face Recognition",
) -> None:
    """Open the camera and run real-time face detection + recognition until 'q', Esc, or Ctrl+C."""
    prev_time = time.perf_counter()
    last_log_time = 0.0

    try:
        with create_camera(
            BACKEND,
            CAMERA_INDEX,
            WINDOW_SIZE,
        ) as cam:
            if HEADLESS:
                print("Running in headless mode. Press Ctrl+C to stop.")

            try:
                cam.open()
            except RuntimeError:
                print("Camera failed to open.")
                
                return

            while True:
                frame = cam.read()
                if frame is None:
                    print("Error: Failed to capture frame.", file=sys.stderr)
                    break

                detections = detector.detect(frame)

                # Recognize each detected face using clean crops before drawing overlays
                results: list[tuple[FaceDetection, FaceMatch]] = []
                for det in detections:
                    face_crop = _crop_face(frame, det)
                    if face_crop is None or face_crop.size == 0:
                        continue
                    match = recognizer.recognize(face_crop, RECOGNIZE_THRESHOLD)
                    results.append((det, match))

                now = time.perf_counter()
                fps = 1.0 / max(now - prev_time, 1e-6)
                prev_time = now

                if any(match.matched for _, match in results):
                    overall_status = "matched"
                elif results:
                    overall_status = "unknown"
                else:
                    overall_status = "no face"

                if HEADLESS:
                    if now - last_log_time >= 1.0:
                        statuses = ", ".join(m.status for _, m in results) or "no face"
                        print(f"Status: {statuses} | Faces: {len(results)} | FPS: {fps:.1f}")
                        last_log_time = now
                    continue

                for det, match in results:
                    _draw_recognition(frame, det, match)

                hud_color = (0, 255, 0) if overall_status == "matched" else (0, 0, 255)
                if overall_status == "no face":
                    hud_color = (255, 255, 255)
                hud = (
                    f"Status: {overall_status} | Faces: {len(results)} | "
                    f"FPS: {fps:.1f} | Press 'q' or 'ESC' to quit"
                )
                cv2.putText(
                    frame,
                    hud,
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    hud_color,
                    2,
                    cv2.LINE_AA,
                )

                cv2.imshow(window_name, frame)

                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
    finally:
        if not HEADLESS:
            cv2.destroyAllWindows()


def main() -> None:
    response = input("(1) Face Recognition\n(2) Upload Face\n").strip()
    
    if response not in ["1", "2"]:
        print("Not a valid option.")
        
        return
            
    detector = FaceDetector(
    model_path=DETECT_MODEL,
    conf=DETECTION_THRESHOLD,
    device=DEVICE,
    )

    if response == "1":
        try:
            recognizer = FaceRecognizer(
                PRE_TRAINED,
                DEVICE,
            )
            loaded_count = recognizer.load_known_faces(FACES_DIRECTORY)
            if loaded_count == 0:
                print(
                    f"Warning: No enrolled face images found in '{FACES_DIRECTORY}'. "
                    "All detected faces will be labeled 'unknown'.",
                    file=sys.stderr,
                )
            else:
                print(f"Loaded {loaded_count} enrolled face image(s) from '{FACES_DIRECTORY}'.")

            run_camera(
                detector,
                recognizer,
            )
        except (ValueError, FileNotFoundError, RuntimeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
    elif response == "2":
        try:
            name = validate_user_name(input("Enter your name: "))
            print("Recording camera for", UPLOAD_DURATION, "seconds... Look at the camera and slowly turn your head.")
            output_dir, saved_count = upload_face(
                detector,
                name,
                FACES_DIRECTORY,
                CAMERA_INDEX,
                BACKEND,
                WINDOW_SIZE,
                UPLOAD_DURATION,
                CAPTURE_INTERVAL,
                "Upload Face",
                HEADLESS,
            )
            if saved_count == 0:
                print(f"No faces were detected during recording. Directory ready at: {output_dir}")
            else:
                print(f"Saved {saved_count} face image(s) to '{output_dir}'.")
        except (ValueError, FileNotFoundError, RuntimeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
