from abc import ABC, abstractmethod

import cv2


class Camera(ABC):
    """Unified camera interface returning BGR NumPy frames."""

    def __enter__(self) -> "Camera":
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    @abstractmethod
    def open(self) -> None:
        """Initialize and start the camera."""

    @abstractmethod
    def read(self):
        """Capture and return a single BGR frame, or None on failure."""

    @abstractmethod
    def close(self) -> None:
        """Stop and release camera resources."""


class OpenCVCamera(Camera):
    """Webcam backend powered by OpenCV's VideoCapture."""

    def __init__(
        self,
        camera_index: int = 0,
        size: tuple[int, int] | None = None,
    ) -> None:
        self.camera_index = camera_index
        self.size = size
        self._cap = self.open()

    def open(self) -> None:
        cap = cv2.VideoCapture(self.camera_index)
        if not cap.isOpened():
            cap.release()
            raise RuntimeError(f"Could not open webcam (index {self.camera_index}).")
        if self.size is not None:
            width, height = self.size
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        return cap

    def read(self):
        ret, frame = self._cap.read()
        return frame if ret else None

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class PiCamera(Camera):
    """Raspberry Pi Camera Module backend powered by Picamera2."""

    def __init__(
        self,
        camera_index: int = 0,
        size: tuple[int, int] = (640, 480),
    ) -> None:
        self.camera_index = camera_index
        self.size = size
        self._picam2 = self.open()

    def open(self) -> None:
        if not _has_picamera2():
            raise RuntimeError("picamera error.")

        picam2 = Picamera2(camera_num=self.camera_index)
        # In libcamera/Picamera2 naming, "RGB888" stores bytes in BGR order for OpenCV.
        config = picam2.create_preview_configuration(
            main={"size": self.size, "format": "RGB888"}
        )
        picam2.configure(config)
        picam2.start()
        return picam2

    def read(self):
        return self._picam2.capture_array()

    def close(self) -> None:
        if self._picam2 is not None:
            try:
                self._picam2.stop()
            finally:
                self._picam2.close()
                self._picam2 = None


def _has_picamera2() -> bool:
    """Return True if picamera2 is importable and detects at least one Pi camera."""
    try:
        from picamera2 import Picamera2

        return len(Picamera2.global_camera_info()) > 0
    except Exception:
        return False


def create_camera(
    backend: str = "auto",
    camera_index: int = 0,
    size: tuple[int, int] = (640, 480),
) -> Camera:
    """Create a Camera instance for the requested backend ('auto', 'picamera2', or 'opencv')."""
    normalized = backend.lower()
    if normalized == "auto":
        if _has_picamera2():
            return PiCamera(camera_index=camera_index, size=size)
        return OpenCVCamera(camera_index=camera_index, size=size)
    if normalized == "picamera2":
        return PiCamera(camera_index=camera_index, size=size)
    if normalized == "opencv":
        return OpenCVCamera(camera_index=camera_index, size=size)
    raise ValueError(
        f"Unsupported camera backend '{backend}'. Expected 'auto', 'opencv', or 'picamera2'."
    )
