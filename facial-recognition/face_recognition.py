import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import torch
import torch.nn.functional as F

try:
    from facenet_pytorch import InceptionResnetV1
except ImportError:
    InceptionResnetV1 = None


INPUT_SIZE = (160, 160)
DEFAULT_FACES_DIR = Path(__file__).resolve().parent / "faces"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


@dataclass(frozen=True)
class FaceMatch:
    """Result of comparing a face crop against all enrolled face images."""

    matched: bool
    status: str  # "matched" or "unknown"
    name: str | None
    similarity: float
    matched_image: Path | None = None


class FaceRecognizer:
    """Face embedding extractor and matcher using facenet-pytorch's InceptionResnetV1."""

    def __init__(
        self,
        pretrained: str = "vggface2",
        device: str | None = None,
    ) -> None:
        if InceptionResnetV1 is None:
            raise RuntimeError(
                "facenet-pytorch is not installed. Install it with: pip install facenet-pytorch"
            )

        self.pretrained = pretrained
        self.device = torch.device(device)
        self._known_embeddings: torch.Tensor | None = None
        self._known_names: list[str] = []
        self._known_paths: list[Path] = []

        print(
            f"Loading InceptionResnetV1 (pretrained='{self.pretrained}') "
            f"on device '{self.device}'..."
        )
        self.model = InceptionResnetV1(pretrained=self.pretrained).eval().to(self.device)

    @staticmethod
    def preprocess(face_bgr) -> torch.Tensor:
        """Convert a cropped BGR face image to a standardized (1, 3, 160, 160) tensor."""
        face_rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(face_rgb, INPUT_SIZE, interpolation=cv2.INTER_AREA)
        tensor = torch.from_numpy(resized).permute(2, 0, 1).unsqueeze(0).float()
        # Match facenet-pytorch fixed_image_standardization: map [0, 255] -> [-1, 1]
        return (tensor - 127.5) / 128.0

    @torch.inference_mode()
    def get_embedding(self, face_bgr) -> torch.Tensor:
        """Return a normalized 512-D face embedding tensor (on CPU) for a cropped BGR face."""
        tensor = self.preprocess(face_bgr).to(self.device)
        embedding = self.model(tensor)
        embedding = F.normalize(embedding, p=2, dim=1)
        return embedding.squeeze(0).cpu()

    def get_embedding_from_path(self, image_path: Path | str) -> torch.Tensor:
        """Load a face image from disk and return its 512-D embedding."""
        path = Path(image_path)
        image = cv2.imread(str(path))
        if image is None:
            raise FileNotFoundError(f"Could not read image at '{path}'.")
        return self.get_embedding(image)

    def load_known_faces(self, faces_dir: Path | str = DEFAULT_FACES_DIR) -> int:
        """Compute and cache embeddings for every image directly inside `faces_dir`.

        Expects files named after each person (e.g. `faces/name_0001.jpg`).
        Subdirectories are ignored. Returns the number of enrolled face images loaded.
        """
        root = Path(faces_dir)
        embeddings: list[torch.Tensor] = []
        names: list[str] = []
        paths: list[Path] = []

        if root.is_dir():
            for path in sorted(root.iterdir()):
                if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
                    continue
                image = cv2.imread(str(path))
                if image is None or image.size == 0:
                    print(f"Warning: Skipping unreadable image '{path}'.", file=sys.stderr)
                    continue
                embeddings.append(self.get_embedding(image))
                names.append(path.stem)
                paths.append(path)

        self._known_embeddings = torch.stack(embeddings) if embeddings else None
        self._known_names = names
        self._known_paths = paths
        return len(embeddings)

    def recognize(self, face_bgr, threshold: float = 0.65) -> FaceMatch:
        """Compare a cropped BGR face against all loaded face images.

        Returns a FaceMatch with `status="matched"` if the highest cosine similarity
        meets or exceeds `threshold`, otherwise `status="unknown"`.
        """
        if self._known_embeddings is None or len(self._known_names) == 0:
            return FaceMatch(matched=False, status="unknown", name=None, similarity=0.0)

        query = self.get_embedding(face_bgr)
        # Embeddings are L2-normalized, so dot product equals cosine similarity.
        scores = torch.mv(self._known_embeddings, query)
        best_idx = int(torch.argmax(scores).item())
        best_score = float(scores[best_idx].item())

        if best_score >= threshold:
            return FaceMatch(
                matched=True,
                status="matched",
                name=self._known_names[best_idx],
                similarity=best_score,
                matched_image=self._known_paths[best_idx],
            )
        return FaceMatch(
            matched=False,
            status="unknown",
            name=None,
            similarity=best_score,
            matched_image=None,
        )

    @staticmethod
    def cosine_similarity(emb1: torch.Tensor, emb2: torch.Tensor) -> float:
        """Compute cosine similarity between two 1-D face embeddings."""
        return float(F.cosine_similarity(emb1.unsqueeze(0), emb2.unsqueeze(0)).item())
