"""Start Dayroll: `python run.py`. Opens your browser at the local address. Close the window to stop."""
import argparse
import logging
import socket
import threading
import webbrowser

import uvicorn

from eventsorter.server import create_app

HOST = "127.0.0.1"  # this computer only, never the network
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
    uvicorn.run(create_app(), host=HOST, port=port, log_level="warning")


if __name__ == "__main__":
    main()
