import shutil
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
from ultralytics import YOLO


DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / "models" / "yolov8n-face.pt"
DEFAULT_MODEL_URLS = (
    "https://huggingface.co/arnabdhar/YOLOv8-Face-Detection/resolve/main/model.pt",
    "https://github.com/YapaLab/yolo-face/releases/download/1.0.0/yolov8n-face.pt",
    "https://huggingface.co/Bingsu/adetailer/resolve/main/face_yolov8n.pt",
)


@dataclass(frozen=True)
class FaceDetection:
    """Single detected face bounding box and metadata."""

    bbox: tuple[int, int, int, int]  # (x1, y1, x2, y2)
    confidence: float
    class_id: int
    label: str


class FaceDetector:
    """Face detector for individual frames."""

    def __init__(
        self,
        model_path: Path | str = DEFAULT_MODEL_PATH,
        conf: float = 0.5,
        device: str | None = None,
        download_urls: tuple[str, ...] = DEFAULT_MODEL_URLS,
    ) -> None:
        self.model_path = Path(model_path)
        self.conf = conf
        self.device = device or self.get_default_device()
        self.download_urls = download_urls

        self._ensure_model_weights()
        print(f"Loading model '{self.model_path.name}' on device '{self.device}'...")
        self.model = YOLO(str(self.model_path))

    def _ensure_model_weights(self) -> Path:
        """Ensure the YOLO face weights exist locally, downloading the default model if needed."""
        if self.model_path.exists():
            return self.model_path

        if self.model_path.resolve() != DEFAULT_MODEL_PATH.resolve():
            raise FileNotFoundError(f"Model file not found at '{self.model_path}'.")

        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.model_path.with_suffix(".pt.tmp")
        last_error: Exception | None = None

        for url in self.download_urls:
            print(f"Downloading YOLO face detection model from {url}...")
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as response, tmp_path.open("wb") as out:
                    shutil.copyfileobj(response, out)
                if tmp_path.stat().st_size == 0:
                    raise RuntimeError("Downloaded file is empty.")
                tmp_path.replace(self.model_path)
                print(f"Download complete: {self.model_path}")
                return self.model_path
            except Exception as exc:
                last_error = exc
                if tmp_path.exists():
                    tmp_path.unlink()
                print(f"Warning: Download failed from {url}: {exc}", file=sys.stderr)

        raise RuntimeError(
            f"Failed to download YOLO face weights from all sources ({last_error}). "
            "You can download a YOLOv8 face .pt file manually and pass it with --model."
        )

    def detect(self, frame) -> list[FaceDetection]:
        """Run YOLO face detection on a single BGR frame."""
        results = self.model.predict(
            frame,
            conf=self.conf,
            device=self.device,
            verbose=False,
        )
        boxes = results[0].boxes
        if boxes is None or len(boxes) == 0:
            return []

        detections: list[FaceDetection] = []
        for box in boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
            conf = float(box.conf[0])
            cls_id = int(box.cls[0])
            label = self.model.names.get(cls_id, "face")
            detections.append(
                FaceDetection(
                    bbox=(x1, y1, x2, y2),
                    confidence=conf,
                    class_id=cls_id,
                    label=label,
                )
            )
        return detections

    @staticmethod
    def draw_detections(
        frame,
        detections: list[FaceDetection],
        color: tuple[int, int, int] = (0, 255, 0),
    ) -> None:
        """Draw bounding boxes and labels for detected faces onto the frame in-place."""
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            text = f"{det.label} {det.confidence:.2f}"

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
                (0, 0, 0),
                2,
                cv2.LINE_AA,
            )
