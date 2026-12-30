"""Local Python safeguards, not an OS sandbox or protection for a separate QQ client."""

import re

QQ_NUMBER = re.compile(r"[1-9][0-9]{4,11}")


def local_only(event, args):
    # The stock runtime fetches model metadata even if no providers are enabled.
    # Reject outbound Python socket calls before DNS.
    if event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
        host = args[0]
    elif event in ("socket.connect", "socket.bind", "socket.sendto"):
        address = args[-1]
        if not isinstance(address, tuple):
            return
        host = address[0]
    else:
        return
    if host not in (None, "localhost", "127.0.0.1", "::1"):
        raise PermissionError("Velora QQ: non-loopback network disabled")


def no_external_programs(event, args):
    if event in {"subprocess.Popen", "os.system", "os.startfile", "os.exec", "os.spawn", "os.posix_spawn"}:
        raise PermissionError("Velora QQ cannot launch an external program")
