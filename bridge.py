"""The shell owns stdin. Losing that pipe revokes the temporary bindings."""

import json
import os
from pathlib import Path
import select
import signal
import socket
import sys
import time

# -I ignores user packages, PYTHONPATH and the working directory.
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from material import describe, photo_palette
from offer import inspect_offer


OWNER = time.monotonic_ns()
GESTURE = (ROOT / "gesture.lua").read_text(encoding="utf-8")


def hyprctl(source):
    # Hyprland's command socket is synchronous. Prepare the complete request
    # before connecting, and never keep it open between gestures.
    address = os.path.join(os.environ["XDG_RUNTIME_DIR"], "hypr", os.environ["HYPRLAND_INSTANCE_SIGNATURE"], ".socket.sock")
    request = ("/eval " + source).encode()
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(2)
        sock.connect(address)
        sock.sendall(request)
        reply = sock.recv(256)
    if reply.strip() != b"ok":
        raise SystemExit("Drag FX requires Hyprland with Lua bindings")


def configure(install):
    hyprctl(f"local owner, install = {OWNER}, {'true' if install else 'false'}\n" + GESTURE)
    if install:
        print(json.dumps({"owner": str(OWNER)}), flush=True)


def check(seq, x, y, photos):
    try:
        formats, urls = inspect_offer(x, y)
    except OSError:
        return False
    items, path = describe(formats, urls)
    if not items:
        return False

    # Ski draws its front 44px card at (4,16) inside a 64px Wayland icon.
    # These are logical coordinates, independent of the monitor's DPR.
    if b"application/x-ski-drag" in formats:
        offset = (26, 38)
    elif b"application/x-gtk-local-dnd" in formats:
        offset = (24, 24)
    else:
        offset = (0, 0)
    # Ask for the *current* position. The pointer can travel a screen while
    # a slow source prepares its URI list. Neither paths nor MIME go to Lua.
    hyprctl(f"local s = __serpantinum_mrmodel_dragfx; if s and s.owner == {OWNER} "
            f"and s.follow then s.follow({seq}) end")
    print(json.dumps({"id": seq, "items": items, "offset": offset}), flush=True)
    if photos and path:
        palette = photo_palette(path)
        if palette:
            print(json.dumps({"id": seq, "palette": palette}), flush=True)
    return True


def main():
    stopping = idle = False

    def stop(*_):
        # Do not interrupt an in-flight install with a racing uninstall.
        nonlocal stopping
        if not stopping:
            stopping = True
            if idle:
                raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    pipe = select.poll()
    pipe.register(sys.stdin, select.POLLHUP)
    if pipe.poll(0):
        return
    try:
        configure(True)
        confirmed = None
        while not stopping:
            idle = True
            line = sys.stdin.readline()
            idle = False
            if not line or stopping or pipe.poll(0):
                break
            if line == "reload\n":
                confirmed = None
                configure(True)
            else:
                seq, x, y, photos = map(int, line.split())
                if seq != confirmed and check(seq, x, y, photos):
                    confirmed = seq
    finally:
        configure(False)


if __name__ == "__main__":
    main()
