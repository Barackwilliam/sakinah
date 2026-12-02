"""Hide the eyes in member photos: find each face and its eyes (YuNet detector, bundled in core/ml) and cover the
eyes with a magenta masquerade mask edged in gold. Members choose this themselves when they upload a photo."""
from django.utils.translation import gettext_lazy as _l
from io import BytesIO
from pathlib import Path
import numpy as np
import math
from PIL import Image, ImageDraw, ImageFilter, ImageOps

MODEL = Path(__file__).parent / "ml" / "face_detection_yunet_2023mar.onnx"
DETECT_SIDE = 1280      # faces are found on a copy no larger than this, which is fast and plenty accurate
_detector = None

def _cv2():
    import cv2   # imported lazily: only needed when a member asks to hide a face
    return cv2

def detect(rgb):
    """One row per face: x, y, w, h, then the landmarks (right eye, left eye, nose, mouth corners), in image pixels."""
    global _detector
    cv2 = _cv2()
    h, w = rgb.shape[:2]
    scale = min(1.0, DETECT_SIDE / max(h, w))
    small = cv2.resize(rgb, (max(1, int(w * scale)), max(1, int(h * scale)))) if scale < 1 else rgb
    if _detector is None:
        _detector = cv2.FaceDetectorYN.create(str(MODEL), "", (320, 320), 0.6, 0.3, 5000)
    _detector.setInputSize((small.shape[1], small.shape[0]))
    _, found = _detector.detect(cv2.cvtColor(small, cv2.COLOR_RGB2BGR))
    if found is None: return []
    return [[float(v) / scale for v in f[:14]] for f in found]

def find_faces(rgb):
    """[(x, y, w, h)] of every face in an RGB numpy image."""
    return [tuple(int(v) for v in f[:4]) for f in detect(rgb)]

def eyes_of(face):
    """(centre x, centre y, eye distance, tilt in degrees) from a detect() row."""
    (rx, ry), (lx, ly) = face[4:6], face[6:8]
    return (rx + lx) / 2, (ry + ly) / 2, max(math.hypot(lx - rx, ly - ry), face[2] * 0.3), math.degrees(math.atan2(ly - ry, lx - rx))

MASK, MASK_LIGHT, GOLD = (176, 18, 92), (227, 28, 121), (212, 166, 42)

def mask_shape(size, face):
    """An L-mode image of the masquerade mask over one face: two eye pieces joined over the nose, tilted with the head."""
    cx, cy, d, tilt = eyes_of(face)
    m = Image.new("L", size, 0); g = ImageDraw.Draw(m)
    for side in (-1, 1):
        ex = cx + side * d / 2
        g.ellipse([ex - d * 0.62, cy - d * 0.40, ex + d * 0.62, cy + d * 0.40], fill=255)
    g.rectangle([cx - d * 0.25, cy - d * 0.22, cx + d * 0.25, cy + d * 0.12], fill=255)
    return m.rotate(-tilt, center=(cx, cy), resample=Image.BICUBIC), d

def mask_eyes(img, faces):
    """Cover the eyes of every face with a magenta mask (a soft sheen, so it reads as fabric) and a thin gold edge."""
    out = img.copy()
    sheen = Image.linear_gradient("L").resize(img.size).point(lambda v: int(v * 0.25))
    fill = Image.composite(Image.new("RGB", img.size, MASK_LIGHT), Image.new("RGB", img.size, MASK), sheen)
    for face in faces:
        shape, d = mask_shape(img.size, face)
        edge = max(3, int(d * 0.06)) | 1
        out.paste(Image.new("RGB", img.size, GOLD), (0, 0), shape.filter(ImageFilter.MaxFilter(edge)).filter(ImageFilter.GaussianBlur(0.8)))
        out.paste(fill, (0, 0), shape.filter(ImageFilter.GaussianBlur(0.8)))
    return out

def hide_faces(data):
    """Return (jpeg bytes, number of faces) with the eyes of every face masked, or (None, 0) when no face was found.
    A photo that already carries the site watermark keeps its marker, so it is not stamped a second time."""
    from .images import MARK, is_marked
    src = Image.open(BytesIO(data))
    marked = is_marked(src)
    img = ImageOps.exif_transpose(src).convert("RGB")
    faces = detect(np.array(img))
    if not faces: return None, 0
    buf = BytesIO()
    mask_eyes(img, faces).save(buf, "JPEG", quality=92, comment=MARK.encode() if marked else b"")
    return buf.getvalue(), len(faces)

NO_FACE = _l("We could not find a face in this photo, so it was not saved. Use a clear photo of your face, or switch off \"Hide my eyes\".")

class HideFaceMixin:
    """Adds a "Hide my eyes" switch to a form with a photo upload; when it is on, the eyes in the new photo are masked."""
    face_field = "photo"
    def add_hide_face(self, initial=False):
        from django import forms
        self.fields["hide_face"] = forms.BooleanField(required=False, initial=initial, label=_l("Hide my eyes"),
                                                      help_text=_l("Cover your eyes with a mask, so you are harder to recognise."))
    def clean(self):
        from django.core.files.uploadedfile import SimpleUploadedFile, UploadedFile
        data = super().clean()
        f = data.get(self.face_field)
        if data.get("hide_face") and isinstance(f, UploadedFile):
            f.seek(0)
            try: hidden, _ = hide_faces(f.read())
            except Exception: hidden = None
            if not hidden: self.add_error(self.face_field, NO_FACE)
            else:
                stem = f.name.rsplit(".", 1)[0]
                data[self.face_field] = SimpleUploadedFile(f"{stem}.jpg", hidden, "image/jpeg")
        return data
