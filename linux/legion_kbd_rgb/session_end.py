"""Hand the keyboard back when Qt dies with the session instead of returning from the event loop.

When the compositor goes away (logout, shutdown, crash), Qt's Wayland plugin calls exit(-1) from
inside the event loop, so `run()` never gets to stop the worker and systemd sees exit code 255.
A C-level atexit hook still runs in that case: it returns the keyboard and exits with 0."""
import ctypes
import logging
import os

log = logging.getLogger(__name__)

_ATEXIT = ctypes.CFUNCTYPE(None, ctypes.c_void_p)
_hook = None  # keeps the ctypes callback alive


def give_back_and_exit(worker, exit_process=os._exit):
    log.warning("Wayland session ended; returning the keyboard to the firmware")
    worker.stop()
    logging.shutdown()
    exit_process(0)


def install(worker):
    """Call before the event loop starts. The hook cannot be unregistered, so a normal shutdown must
    leave through `os._exit` rather than let Python finalize and then run the hook."""
    global _hook
    _hook = _ATEXIT(lambda _arg: give_back_and_exit(worker))
    # glibc has no exported atexit(); this is what it expands to.
    ctypes.CDLL(None).__cxa_atexit(_hook, None, None)

