"""Register this container in Consul, so Traefik can find and load-balance it."""

import json
import os
import socket
import time
import urllib.request


def register(name: str, port: int, tags: list[str]) -> None:
    """Add this container; Consul drops it a minute after its port stops answering."""
    host = socket.gethostname()
    address = socket.gethostbyname(host)
    service = {
        "ID": f"{name}-{host}",
        "Name": name,
        "Address": address,
        "Port": port,
        "Tags": tags,
        "Check": {
            "TCP": f"{address}:{port}",
            "Interval": "10s",
            "DeregisterCriticalServiceAfter": "1m",
        },
    }
    url = os.environ.get("CONSUL_URL", "http://consul:8500")
    request = urllib.request.Request(
        f"{url}/v1/agent/service/register",
        data=json.dumps(service).encode(),
        method="PUT",
    )
    for _ in range(15):  # Consul may start after the app: try for about 30 s
        try:
            with urllib.request.urlopen(request, timeout=2):
                pass
            return
        except OSError:
            time.sleep(2)
