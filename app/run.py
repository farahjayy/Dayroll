"""Start Dayroll: `python run.py`. Opens your browser at the local address. Close the window to stop."""
import argparse
import logging
import socket
import threading
import time
import webbrowser

import uvicorn

from eventsorter.phone import find_lan_ip
from eventsorter.server import create_app

HOST = "127.0.0.1"  # this computer only; the Wi-Fi address is added only while "Allow my phone" is on
DEFAULT_PORT = 8765


def free_port(preferred: int) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            try:
                probe.bind((HOST, port))
                return probe.getsockname()[1]
            except OSError:
                continue
    raise SystemExit("No free port found.")


class WifiListener:
    """A second server on the laptop's Wi-Fi address, running only while phone access is switched on."""

    def __init__(self, port: int) -> None:
        self.port = port
        self.app = None
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> str:
        ip = find_lan_ip()
        if ip is None:
            raise RuntimeError("This laptop isn't on a home Wi-Fi or wired network, so a phone can't reach it.")
        config = uvicorn.Config(self.app, host=ip, port=self.port, log_level="warning")
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        deadline = time.monotonic() + 5
        while not self._server.started and time.monotonic() < deadline:
            if not self._thread.is_alive():
                raise RuntimeError("Couldn't open the Wi-Fi address. Is something else using the port?")
            time.sleep(0.05)
        return f"http://{ip}:{self.port}/"

    def stop(self) -> None:
        if self._server:
            self._server.should_exit = True
        if self._thread:
            self._thread.join(timeout=5)
        self._server = self._thread = None


def main() -> None:
    parser = argparse.ArgumentParser(description="Start Dayroll")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    port = free_port(args.port)
    url = f"http://{HOST}:{port}/"
    print(f"\n  Dayroll is running at {url}\n  Keep this window open while you use it. Close it to stop.\n")
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    wifi = WifiListener(port)
    wifi.app = create_app(lan=wifi)
    uvicorn.run(wifi.app, host=HOST, port=port, log_level="warning")


if __name__ == "__main__":
    main()
