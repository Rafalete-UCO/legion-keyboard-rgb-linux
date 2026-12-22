"""Loading a QML window with a single, actionable error when it fails."""
from pathlib import Path

from PySide6.QtCore import QUrl


class QmlLoadError(RuntimeError):
    """A QML window could not be created; the message says what to do about it."""


def failure_message(what, errors):
    text = "\n".join(errors)
    if "org.kde.layershell" in text and "not installed" in text:
        return (f"could not create {what}: the layer-shell QML module is missing; install the package that "
                "provides it (qml6-module-org-kde-layershell on Debian/Ubuntu, layer-shell-qt elsewhere)")
    return f"could not create {what} (is layer-shell-qt installed?): {text}"


def load_window(engine, qml_name, what):
    errors = []
    engine.setOutputWarningsToStandardError(False)  # the one error below carries them; Qt would print them again
    engine.warnings.connect(lambda ws: errors.extend(w.toString() for w in ws))
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name(qml_name))))
    if not engine.rootObjects():
        raise QmlLoadError(failure_message(what, errors))
    return engine.rootObjects()[0]
