"""Generate binary UI assets that are not stored as text in the repo.

Creates icon_256.png (pre-sized red shield for the start page, derived
from icon_512.png) and assets/check-white.png (checkbox tick, bytes
embedded in core/styles.py). Run before packaging:

    python tools/make_assets.py
"""

import base64
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)


def main() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QGuiApplication, QPixmap

    QGuiApplication(sys.argv)
    source = QPixmap(os.path.join(ROOT, "icon_512.png"))
    if source.isNull():
        print("icon_512.png not found or unreadable")
        return 1
    scaled = source.scaled(
        256, 256, Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    scaled.save(os.path.join(ROOT, "icon_256.png"), "PNG")
    print("wrote icon_256.png")

    from core.styles import _CHECK_PNG_BASE64

    assets = os.path.join(ROOT, "assets")
    os.makedirs(assets, exist_ok=True)
    with open(os.path.join(assets, "check-white.png"), "wb") as f:
        f.write(base64.b64decode(_CHECK_PNG_BASE64))
    print("wrote assets/check-white.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
