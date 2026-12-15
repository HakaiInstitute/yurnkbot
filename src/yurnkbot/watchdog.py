"""Exit the process if the Socket Mode connection stays down too long.

A wedged Socket Mode client can keep the process alive while it never
reconnects. Exiting lets the container's restart policy start a fresh one.
"""

import logging
import os
import threading
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


def start_watchdog(
    is_healthy: Callable[[], bool],
    timeout: float,
    interval: float,
    exit_fn: Callable[[int], None] = os._exit,
) -> threading.Thread:
    """Poll `is_healthy` every `interval` seconds in a daemon thread.

    If it has not returned True for `timeout` seconds, call `exit_fn(1)`.
    The timeout also serves as the startup grace period.
    """

    def run():
        last_healthy = time.monotonic()
        while True:
            time.sleep(interval)
            try:
                healthy = is_healthy()
            except Exception:
                logger.exception("Watchdog health check raised")
                healthy = False

            now = time.monotonic()
            if healthy:
                last_healthy = now
            elif now - last_healthy > timeout:
                logger.error(
                    "Socket Mode connection down for %.0fs (limit %.0fs). "
                    "Exiting so the process can be restarted.",
                    now - last_healthy,
                    timeout,
                )
                exit_fn(1)
                return

    thread = threading.Thread(target=run, name="socket-mode-watchdog", daemon=True)
    thread.start()
    return thread
