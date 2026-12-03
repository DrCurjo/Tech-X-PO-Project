import re
import sys
import time
from pathlib import Path

import cv2

from camera import create_camera
from face_detection import FaceDetection, FaceDetector


def validate_user_name(name: str) -> str:
    """Validate and normalize a user name for use in image filenames."""
    cleaned = name.strip()
    if not cleaned:
        raise ValueError("Name cannot be empty.")
    if cleaned in {".", ".."} or any(sep in cleaned for sep in ("/", "\\")):
        raise ValueError("Name cannot contain path separators or be '.'/'..'.")
    return cleaned


def _next_image_index(faces_dir: Path, name: str) -> int:
    """Return the next sequential index for `name` so new captures do not overwrite existing files."""
    max_idx = 0
    pattern = re.compile(rf"^{re.escape(name)}_(\d+)\.jpg$", re.IGNORECASE)
    for path in faces_dir.iterdir():
        if path.is_file():
            match = pattern.match(path.name)
            if match:
                max_idx = max(max_idx, int(match.group(1)))
    return max_idx + 1


def _select_primary_face(detections: list[FaceDetection]) -> FaceDetection:
    """Select the largest detected face (by bounding box area) in the frame."""
    return max(
        detections,
        key=lambda det: (det.bbox[2] - det.bbox[0]) * (det.bbox[3] - det.bbox[1]),
    )


def _crop_face(frame, detection: FaceDetection):
    """Safely crop the face region from a BGR frame."""
    height, width = frame.shape[:2]
    x1, y1, x2, y2 = detection.bbox
    x1 = max(0, min(x1, width))
    y1 = max(0, min(y1, height))
    x2 = max(0, min(x2, width))
    y2 = max(0, min(y2, height))
    if x2 <= x1 or y2 <= y1:
        return None
    return frame[y1:y2, x1:x2]


def upload_face(
    detector: FaceDetector,
    name: str,
    faces_dir: Path,
    camera_index: int,
    camera_backend: str,
    resolution: tuple[int, int],
    duration_seconds: float,
    capture_interval: float,
    window_name: str,
    headless: bool = False,
) -> tuple[Path, int]:
    """Record the camera for `duration_seconds` and save cropped face `.jpg` images.

    Images are saved directly under `faces/<name>_XXXX.jpg`.
    Returns `(output_dir, saved_count)`.
    """
    clean_name = validate_user_name(name)
    output_dir = Path(faces_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    next_index = _next_image_index(output_dir, clean_name)
    saved_count = 0
    start_time: float | None = None
    last_capture_time = -capture_interval

    try:
        with create_camera(
            backend=camera_backend,
            camera_index=camera_index,
            size=resolution,
        ) as cam:
            while True:
                frame = cam.read()
                if frame is None:
                    print("Error: Failed to capture frame.", file=sys.stderr)
                    break

                now = time.perf_counter()
                if start_time is None:
                    start_time = now

                elapsed = now - start_time
                remaining = max(0.0, duration_seconds - elapsed)

                detections = detector.detect(frame)

                if detections and (elapsed - last_capture_time) >= capture_interval:
                    primary = _select_primary_face(detections)
                    face_crop = _crop_face(frame, primary)
                    if face_crop is not None and face_crop.size > 0:
                        output_path = output_dir / f"{clean_name}_{next_index:04d}.jpg"
                        if cv2.imwrite(str(output_path), face_crop):
                            next_index += 1
                            saved_count += 1
                            last_capture_time = elapsed

                if not headless:
                    display_frame = frame.copy()
                    detector.draw_detections(display_frame, detections)
                    hud = (
                        f"Uploading: {clean_name} | Time left: {remaining:.1f}s | "
                        f"Saved: {saved_count} | Press 'q' to cancel"
                    )
                    cv2.putText(
                        display_frame,
                        hud,
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.65,
                        (0, 255, 0),
                        2,
                        cv2.LINE_AA,
                    )
                    cv2.imshow(window_name, display_frame)

                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), 27):
                        break

                if elapsed >= duration_seconds:
                    break
    except KeyboardInterrupt:
        pass
    finally:
        if not headless:
            cv2.destroyAllWindows()

    return output_dir, saved_count
