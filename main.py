#!/usr/bin/env python3
import sys, os, time, base64, traceback
import numpy as np
import requests
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtCore import QObject, Signal, Property, QByteArray, QBuffer, QIODevice, Slot
from PySide6.QtMultimedia import QVideoFrame

# -----------------------------------------------------------------------------
# 1) Backend: QML properties for overlay, including error/status
# -----------------------------------------------------------------------------
class TranslatorBackend(QObject):
    hebrewTextChanged = Signal(str)
    englishTextChanged = Signal(str)
    errorTextChanged = Signal(str)

    def __init__(self):
        super().__init__()
        self._hebrew = ""
        self._english = ""
        self._error = ""

    @Property(str, notify=hebrewTextChanged)  # type: ignore
    def hebrewText(self): return self._hebrew

    @Property(str, notify=englishTextChanged)  # type: ignore
    def englishText(self): return self._english

    @Property(str, notify=errorTextChanged)  # type: ignore
    def errorText(self): return self._error

    @Slot(str, str, str)
    def updateAll(self, hebrew, english, error):
        updated = False
        if hebrew != self._hebrew:
            self._hebrew = hebrew
            self.hebrewTextChanged.emit(hebrew)
            updated = True
        if english != self._english:
            self._english = english
            self.englishTextChanged.emit(english)
            updated = True
        if error != self._error:
            self._error = error
            self.errorTextChanged.emit(error)
            updated = True
        return updated

# -----------------------------------------------------------------------------
# 2) OCR & Translation logic (modular for future swaps)
# -----------------------------------------------------------------------------
OCR_URL = "https://vision.googleapis.com/v1/images:annotate"
OCR_KEY = os.getenv("GOOGLE_OCR_KEY")

def call_ocr_api(image_bytes: bytes) -> str:
    if not OCR_KEY:
        raise RuntimeError("Missing GOOGLE_OCR_KEY environment variable.")
    b64 = base64.b64encode(image_bytes).decode('utf-8')
    payload = {
        "requests": [{
            "image": {"content": b64},
            "features": [{"type": "TEXT_DETECTION", "maxResults": 1}]
        }]
    }
    resp = requests.post(f"{OCR_URL}?key={OCR_KEY}", json=payload, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    try:
        return data["responses"][0]["fullTextAnnotation"]["text"]
    except Exception:
        return ""

def paleo_to_modern(paleo: str) -> str:
    try:
        from translators.paleo_map import MAPPING
        return "".join(MAPPING.get(ch, ch) for ch in paleo)
    except Exception:
        return paleo

def translate_hebrew_to_english(hebrew: str) -> str:
    # Replace with real API if needed.
    return f"[EN] {hebrew}"

# -----------------------------------------------------------------------------
# 3) Main Application: QML, threading, video frame capture
# -----------------------------------------------------------------------------
def main():
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()
    backend = TranslatorBackend()
    engine.rootContext().setContextProperty("backend", backend)

    engine.load('qml/main.qml')
    if not engine.rootObjects():
        sys.exit("Failed to load QML")

    root = engine.rootObjects()[0]
    view = root.findChild(QObject, "viewfinder")
    if view is None:
        sys.exit("Error: 'viewfinder' object not found in QML.")
    video_sink = view.property("videoSink")

    last_ts = 0
    MIN_INTERVAL = 1.0
    executor = ThreadPoolExecutor(max_workers=1)
    pending = [False]  # Mutable closure to track if a task is running

    def process_frame_in_background(jpeg_bytes):
        """Runs in background thread: OCR, transliteration, translation."""
        hebrew = english = error = ""
        try:
            raw_text = call_ocr_api(jpeg_bytes)
            hebrew = paleo_to_modern(raw_text)
            english = translate_hebrew_to_english(hebrew)
        except Exception as ex:
            error = f"OCR Error: {str(ex)}\n{traceback.format_exc(limit=1)}"
        return hebrew, english, error

    def on_frame(frame: QVideoFrame):
        nonlocal last_ts
        now = time.time()
        if now - last_ts < MIN_INTERVAL or pending[0]:
            return
        last_ts = now
        # Convert to QImage and encode as JPEG
        img = frame.toImage().convertToFormat(QImage.Format_RGB888) # type: ignore
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly) # type: ignore
        img.save(buf, b'JPEG')
        jpeg_bytes = ba.data()
        pending[0] = True

        # Dispatch OCR to background thread
        future = executor.submit(process_frame_in_background, jpeg_bytes)

        def done_callback(fut):
            pending[0] = False
            hebrew, english, error = fut.result()
            # Update UI properties on the main thread
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: backend.updateAll(hebrew, english, error))

        future.add_done_callback(done_callback)

    video_sink.videoFrameChanged.connect(on_frame)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
