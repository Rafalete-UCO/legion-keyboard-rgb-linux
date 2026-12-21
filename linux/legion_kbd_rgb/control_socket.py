"""Local socket adapter: forwards one command line per connection to `commands.execute`."""
from PySide6.QtCore import QObject
from PySide6.QtNetwork import QLocalServer

from . import commands


class ControlSocket(QObject):
    def __init__(self, path, controller, quit, parent=None):
        super().__init__(parent)
        self._controller, self._quit = controller, quit
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        QLocalServer.removeServer(path)  # __main__ checked that nobody is listening
        if not self._server.listen(path):
            raise RuntimeError(f"cannot listen on {path}: {self._server.errorString()}")
        self._server.newConnection.connect(self._on_connection)

    def close(self):
        self._server.close()

    def _on_connection(self):
        while conn := self._server.nextPendingConnection():
            conn.disconnected.connect(conn.deleteLater)
            conn.readyRead.connect(lambda c=conn: self._on_ready(c))
            if conn.canReadLine():
                self._on_ready(conn)

    def _on_ready(self, conn):
        if not conn.canReadLine():
            return
        line = bytes(conn.readLine().data()).decode(errors="replace")
        try:
            reply = commands.execute(line, self._controller, quit=self._quit) or "ok"
        except commands.CommandError as e:
            reply = f"error: {e}"
        conn.write(reply.encode() + b"\n")
        conn.disconnectFromServer()
