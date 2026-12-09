"""Can Qt open a window on this Linux system?

When a system library Qt needs is missing, or its web engine can't start the graphics driver, Qt aborts the whole
process instead of raising an error, so the app can't catch it and fall back to the browser. So the app asks a
separate process first: `qt_works()` starts this check (the packaged app runs itself with --qt-probe) and only
opens a Qt window if it succeeded.
No imports at module level beyond the standard library, so the check starts fast and has no side effects.
"""
import os
import subprocess
import sys

PROBE_FLAG = "--qt-probe"


def probe():
    """Run in the child process: draw a page in a web view that is never put on screen, then exit 0.

    Loading Qt isn't enough. Where the web engine can't start the graphics driver (one newer than the libraries it
    was built against, say), it aborts on its GPU thread only once a view draws, so the check must get that far."""
    try:
        from PyQt6.QtCore import Qt, QTimer
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        from PyQt6.QtWidgets import QApplication
        app = QApplication(["para-probe"])
        view = QWebEngineView()
        view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        view.resize(64, 64)
        drawn = []
        # The GPU thread starts before the page has loaded (and aborts then); a short margin for a slower machine.
        view.loadFinished.connect(lambda ok: QTimer.singleShot(300, lambda: (drawn.append(ok), app.quit())))
        view.setHtml("<p>Para</p>")
        view.show()
        QTimer.singleShot(15000, app.quit)
        app.exec()
        if not (drawn and drawn[0]):
            print("Qt probe failed: the web view didn't draw a page", file=sys.stderr)
            return 1
        return 0
    except Exception as e:  # noqa: BLE001 - any failure means: don't use Qt
        print(f"Qt probe failed: {e.__class__.__name__}: {e}", file=sys.stderr)
        return 1


def qt_works(timeout=30):
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, PROBE_FLAG]
    else:
        cmd = [sys.executable, "-c", "import sys; from para.qtprobe import probe; sys.exit(probe())"]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=timeout, env=dict(os.environ),
                                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    except (OSError, subprocess.TimeoutExpired):
        return False
    if result.returncode != 0:
        tail = (result.stderr or b"").decode("utf-8", "replace").strip().splitlines()[-3:]
        print("Qt can't open a window here; using the browser. " + " | ".join(tail), flush=True)
    return result.returncode == 0
