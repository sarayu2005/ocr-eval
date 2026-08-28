"""
Apply realistic scan/photo degradations to test OCR robustness.

Each function takes a BGR image (as loaded by cv2.imread) and returns a
degraded BGR image. Kept simple and inspectable — the point of this
assignment is to reason about *why* these degradations matter, not to
build a generic augmentation library.
"""
import cv2
import numpy as np
import os


def apply_skew(img, angle_deg=4.0):
    """Slight rotation — simulates a document placed at an angle on a
    scanner bed or photographed off-axis. Small angles (2-6 deg) are the
    realistic case; large angles are a distinct 'orientation detection'
    problem, not a robustness one, so we deliberately stay small."""
    h, w = img.shape[:2]
    center = (w // 2, h // 2)
    matrix = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    return cv2.warpAffine(
        img, matrix, (w, h),
        borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255)
    )


def reduce_contrast(img, alpha=0.5, beta=60):
    """Lower contrast + raise brightness — simulates a washed-out scan or
    a photo taken under harsh overhead light. alpha<1 compresses the
    dynamic range; beta lifts blacks toward gray."""
    return cv2.convertScaleAbs(img, alpha=alpha, beta=beta)


def add_blur(img, ksize=3):
    """Mild Gaussian blur — simulates focus miss on a phone camera, or a
    low-DPI scan. ksize kept small (3-5) since a real scan blur is rarely
    severe; severe blur would make the doc illegible to a human too."""
    return cv2.GaussianBlur(img, (ksize, ksize), 0)


def add_noise(img, sigma=15):
    """Gaussian sensor noise — simulates a low-quality phone camera sensor
    or low-light capture, distinct from blur (noise is high-frequency,
    blur is low-frequency signal loss)."""
    noise = np.random.normal(0, sigma, img.shape).astype(np.float32)
    noisy = img.astype(np.float32) + noise
    return np.clip(noisy, 0, 255).astype(np.uint8)


def jpeg_compress(img, quality=30):
    """Re-encode through a low-quality JPEG pass — simulates a document
    forwarded through WhatsApp/email compression, which is extremely
    common for real land-registry submissions."""
    ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("JPEG encode failed")
    return cv2.imdecode(enc, cv2.IMREAD_COLOR)


def degrade_pipeline(img):
    """Apply a combined, realistic degradation: skew + reduced contrast
    + mild blur + noise + jpeg compression, in the order they'd actually
    stack in real life (physical skew happens first, compression last)."""
    out = apply_skew(img, angle_deg=4.0)
    out = reduce_contrast(out, alpha=0.6, beta=40)
    out = add_blur(out, ksize=3)
    out = add_noise(out, sigma=10)
    out = jpeg_compress(out, quality=35)
    return out


DEGRADATIONS = {
    "skew": lambda img: apply_skew(img, angle_deg=4.0),
    "low_contrast": lambda img: reduce_contrast(img, alpha=0.6, beta=40),
    "blur": lambda img: add_blur(img, ksize=3),
    "noise": lambda img: add_noise(img, sigma=15),
    "jpeg_compressed": lambda img: jpeg_compress(img, quality=30),
    "combined": degrade_pipeline,
}


def degrade_all(input_dir, output_dir):
    """Apply every degradation in DEGRADATIONS to every PNG in input_dir,
    writing each variant to output_dir/<degradation_name>/<original_name>."""
    os.makedirs(output_dir, exist_ok=True)
    files = sorted(f for f in os.listdir(input_dir) if f.endswith(".png"))
    for name, fn in DEGRADATIONS.items():
        variant_dir = os.path.join(output_dir, name)
        os.makedirs(variant_dir, exist_ok=True)
        for f in files:
            img = cv2.imread(os.path.join(input_dir, f))
            if img is None:
                print(f"  [skip] could not read {f}")
                continue
            degraded = fn(img)
            out_path = os.path.join(variant_dir, f)
            cv2.imwrite(out_path, degraded)
        print(f"  [{name}] wrote {len(files)} files -> {variant_dir}")


if __name__ == "__main__":
    import sys
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for doc in ["doc1_scoped", "doc2_scoped"]:
        in_dir = os.path.join(base, "data", "originals", doc)
        out_dir = os.path.join(base, "data", "degraded", doc)
        print(f"Degrading {doc}...")
        degrade_all(in_dir, out_dir)
