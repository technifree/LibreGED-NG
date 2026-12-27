"""Bounded login throttling and explicit HTTP host validation."""
import ipaddress
import time
from urllib.parse import urlsplit


def host_allowed(values, network, configured=None):
    if len(values) != 1:
        return False
    raw = values[0]
    if not raw or any(c.isspace() or c in '/\\@?#,%' for c in raw):
        return False
    try:
        parsed = urlsplit('http://' + raw)
        host = parsed.hostname
        port = parsed.port
        if not host or (port is not None and not 1 <= port <= 65535):
            return False
        # Reject malformed authority, including empty ports and bracket suffixes.
        canonical = ('[' + host + ']') if ':' in host else host
        if raw.lower() != canonical + (':' + str(port) if port is not None else ''):
            return False
    except ValueError:
        return False
    if host in ('localhost', '127.0.0.1', '::1'):
        return True
    if not network:
        return False
    if configured is not None:
        return host == configured
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private and not ip.is_unspecified and not ip.is_multicast
    except ValueError:
        return False


class LoginThrottle:
    """Caller holds the application's auth lock. Never trust forwarded IP headers."""
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.entries = {}
        self.admin = (0, 0)

    def blocked(self, source, username):
        now = self.clock()
        self.entries = {k:v for k,v in self.entries.items() if v[1] > now}
        count, expiry = self.admin
        if expiry <= now:
            self.admin = (0, 0)
        return (self.entries.get(source, (0,0))[0] >= 8 or
                (username == 'admin' and self.admin[0] >= 12) or
                (source not in self.entries and len(self.entries) >= 4096))

    def failure(self, source, username):
        now = self.clock()
        count, expiry = self.entries.get(source, (0,0))
        self.entries[source] = (count + 1, expiry if expiry > now else now + 300)
        if username == 'admin':
            count, expiry = self.admin
            self.admin = (count + 1, expiry if expiry > now else now + 300)

    def success(self, source, username):
        self.entries.pop(source, None)
        if username == 'admin':
            self.admin = (0,0)
