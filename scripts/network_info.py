"""Detect local LAN IPv4 addresses and print shareable IntraSocial URLs."""

from __future__ import annotations

import socket
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings


def get_lan_ipv4_addresses() -> list[str]:
    """Discover non-loopback IPv4 addresses bound to local network interfaces."""
    ips: set[str] = set()
    # Primary outbound interface detection (no packets actually sent on UDP connect)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("10.255.255.255", 1))
            local_ip = sock.getsockname()[0]
            if local_ip and not local_ip.startswith("127."):
                ips.add(local_ip)
    except OSError:
        pass

    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                ips.add(ip)
    except OSError:
        pass

    return sorted(ips)


def main() -> None:
    settings = get_settings()
    scheme = "https" if settings.tls_enabled else "http"
    ips = get_lan_ipv4_addresses()

    print("=== IntraSocial Network Endpoints ===")
    print(f"Local UI  : {scheme}://127.0.0.1:{settings.ui_port}")
    print(f"Local API : {scheme}://127.0.0.1:{settings.api_port}/docs")
    if ips:
        for ip in ips:
            print(f"LAN UI    : {scheme}://{ip}:{settings.ui_port}")
            print(f"LAN API   : {scheme}://{ip}:{settings.api_port}/docs")
    else:
        print("No external LAN IPv4 interface detected (check Wi-Fi/Ethernet connection).")


if __name__ == "__main__":
    main()
