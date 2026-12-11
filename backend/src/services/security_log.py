"""Security records without personal data nor credentials (contracts.md §4.1; FR-105, T056)."""

from __future__ import annotations

import ipaddress
import json
import logging
from datetime import UTC, datetime

security_log = logging.getLogger("security")


def truncate_ip(ip: str | None) -> str | None:
    """Network of the address (/24 for IPv4, /48 for IPv6): enough to spot an attack."""
    if not ip:
        return None
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return None
    prefix = 24 if address.version == 4 else 48
    return str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False).network_address)


def log_security_event(event: str, *, route: str, ip: str | None, reason: str) -> None:
    security_log.warning(
        json.dumps(
            {
                "event": event,
                "route": route,
                "ip": truncate_ip(ip),
                "received_at": datetime.now(UTC).isoformat(),
                "reason": reason,
            }
        )
    )
