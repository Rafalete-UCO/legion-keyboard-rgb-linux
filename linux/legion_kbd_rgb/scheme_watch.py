"""Qt adapter: calls `on_change` when the scheme file may have changed.

Caelestia rewrites scheme.json whole, which drops a watch on the file itself, so its
directory is watched too, and the file watch is put back whenever the file is there.
While the directory does not exist yet, its nearest existing parent is watched instead.
A burst of changes becomes one call.
"""
import logging

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer

log = logging.getLogger(__name__)

SETTLE_MS = 200  # wait this long after the last change, so the file is written whole


class SchemeWatcher(QObject):
    def __init__(self, path, on_change, parent=None):
        super().__init__(parent)
        self._file = path
        self._timer = QTimer(self, singleShot=True, interval=SETTLE_MS)
        self._timer.timeout.connect(on_change)
        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(self._changed)
        self._watcher.fileChanged.connect(self._changed)
        self._watch()

    def _watch(self):
        """Watch the nearest existing directory towards the file, and the file if it is there."""
        target = self._file.parent
        while not target.is_dir() and target != target.parent:
            target = target.parent
        wanted = [str(target)] + ([str(self._file)] if self._file.is_file() else [])
        stale = [p for p in self._watcher.directories() + self._watcher.files() if p not in wanted]
        if stale:
            self._watcher.removePaths(stale)
        missing = [p for p in wanted if p not in self._watcher.directories() + self._watcher.files()]
        if missing:
            self._watcher.addPaths(missing)
            log.debug("Watching %s for wallpaper scheme changes", ", ".join(missing))

    def _changed(self, _path):
        self._watch()  # the file or the directory may have appeared, been replaced or gone
        self._timer.start()
