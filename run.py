"""Start PlacementPilot for this laptop and every device on the same Wi-Fi, and print both links.

    python run.py              (port 8000, reloads when code changes)
    python run.py --port 9000
    python run.py --local      (this laptop only)

The first time, Windows may ask whether Python may use the network: allow "Private networks".
"""

import argparse
import os
import socket

import uvicorn


def wifi_ip() -> str | None:
    """This machine's address on the local network (Wi-Fi or LAN), or None if it is offline.

    Connecting a UDP socket sends no packet; it only asks the OS which interface it would use.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


def links(port: int, local_only: bool) -> list[str]:
    found = [f"http://localhost:{port}"]
    ip = None if local_only else wifi_ip()
    if ip:
        found.append(f"http://{ip}:{port}")
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--local", action="store_true", help="only this laptop, not the Wi-Fi")
    parser.add_argument("--no-reload", action="store_true")
    args = parser.parse_args()
    # The server prints these once it is ready (app/api/main.py), so they are the last lines you see.
    os.environ["PP_LINKS"] = " ".join(links(args.port, args.local))
    uvicorn.run("app.api.main:app", host="127.0.0.1" if args.local else "0.0.0.0", port=args.port,
                reload=not args.no_reload)


if __name__ == "__main__":
    main()
