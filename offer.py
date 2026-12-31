"""One short-lived Wayland client, never a drop target in the desktop shell.

Qt reads a drag's URI list synchronously. A stalled sender must not stall the
shell or keep an input surface mapped. Use only the core Wayland protocol and
wlr-layer-shell v1 here. No keyboard, pointer, selection or data-control objects.
"""

import os
import select
import socket
import struct
import time


# Object IDs are local to a single connection, discarded after the first enter.
DISPLAY, REGISTRY, READY, COMPOSITOR, SEAT, SHM, MANAGER, SHELL = range(1, 9)
DEVICE, SURFACE, LAYER, POOL, BUFFER, UNMAPPED = range(9, 15)
GLOBALS = {
    b"wl_compositor": (COMPOSITOR, 1), b"wl_seat": (SEAT, 1),
    b"wl_shm": (SHM, 1), b"wl_data_device_manager": (MANAGER, 3),
    b"zwlr_layer_shell_v1": (SHELL, 1),
}
URI_LIST = b"text/uri-list"
WIDTH, HEIGHT = 112, 88


def string(value):
    size = len(value) + 1
    return struct.pack("=I", size) + value + bytes(1 + (-size % 4))


def unpack_string(body, offset=0):
    size, = struct.unpack_from("=I", body, offset)
    return body[offset + 4:offset + 3 + size]


def request(obj, opcode, *args):
    body = b"".join(string(a) if isinstance(a, bytes) else struct.pack("=I", a & 0xffffffff) for a in args)
    return struct.pack("=II", obj, ((8 + len(body)) << 16) | opcode) + body


def send_fd(sock, message, fd):
    if sock.sendmsg([message], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack("i", fd))]) != len(message):
        raise ConnectionError("short Wayland request")


def events(sock, deadline):
    packet = bytearray()
    while True:
        left = deadline - time.monotonic()
        if left <= 0 or not select.select([sock], [], [], left)[0]:
            return
        chunk = sock.recv(16384)
        if not chunk:
            return
        packet.extend(chunk)
        while len(packet) >= 8:
            obj, header = struct.unpack_from("=II", packet)
            size, opcode = header >> 16, header & 0xffff
            if size < 8 or size % 4 or (obj == DISPLAY and opcode == 0):
                raise ConnectionError("invalid Wayland response or display error")
            if len(packet) < size:
                break
            yield obj, opcode, bytes(packet[8:size])
            del packet[:size]


def map_probe(sock, x, y):
    # The implicit output is the one currently under the pointer in Hyprland.
    # No keyboard interactivity, no exclusive zone. A zero-filled ARGB buffer.
    sock.sendall(request(MANAGER, 1, DEVICE, SEAT) + request(COMPOSITOR, 0, SURFACE)
                 + request(SHELL, 0, LAYER, SURFACE, 0, 3, b"mrmodel-dragfx-offer")
                 + request(LAYER, 0, WIDTH, HEIGHT) + request(LAYER, 1, 5)  # top left
                 + request(LAYER, 2, -1) + request(LAYER, 3, max(0, y - HEIGHT // 2), 0, 0, max(0, x - WIDTH // 2))
                 + request(SURFACE, 6))
    fd = os.memfd_create("dragfx-offer")
    try:
        size = WIDTH * HEIGHT * 4
        os.ftruncate(fd, size)
        send_fd(sock, request(SHM, 0, POOL, size), fd)
    finally:
        os.close(fd)
    sock.sendall(request(POOL, 0, BUFFER, 0, WIDTH, HEIGHT, WIDTH * 4, 0) + request(POOL, 1))


def probe(sock, x, y, writer):
    globals_by_type = {}
    offers = {}
    result = None
    sock.sendall(request(DISPLAY, 1, REGISTRY) + request(DISPLAY, 0, READY))
    for obj, op, data in events(sock, time.monotonic() + 0.052):
        if obj == REGISTRY and op == 0:
            interface = unpack_string(data, 4)
            if interface in GLOBALS:
                name, = struct.unpack_from("=I", data)
                globals_by_type.setdefault(interface, name)
        elif obj == READY:
            if len(globals_by_type) != len(GLOBALS):
                return None
            # wl_map reserves new client IDs consecutively. A compositor can
            # advertise globals in any order, so bind in our ID order instead.
            sock.sendall(b"".join(request(REGISTRY, 0, globals_by_type[key], key, version, oid)
                                  for key, (oid, version) in GLOBALS.items()))
            map_probe(sock, x, y)
        elif obj == LAYER and op == 0 and result is None:
            serial, = struct.unpack_from("=I", data)
            sock.sendall(request(LAYER, 6, serial) + request(SURFACE, 1, BUFFER, 0, 0)
                         + request(SURFACE, 2, 0, 0, WIDTH, HEIGHT) + request(SURFACE, 6))
        elif obj == DEVICE and op == 0:  # data_offer; only enter below can select it
            offer, = struct.unpack("=I", data)
            offers[offer] = set()
        elif obj in offers and op == 0:
            offers[obj].add(unpack_string(data))
        elif obj == DEVICE and op == 1 and result is None:
            serial, surface, _, _, offer = struct.unpack("=IIiiI", data)
            if surface != SURFACE or offer not in offers:
                return None
            result = offers[offer]
            # Never accept a MIME type or action, finish a transfer, read text,
            # or wait for the sender with our surface present.
            if URI_LIST in result:
                send_fd(sock, request(offer, 1, URI_LIST), writer)
            sock.sendall(request(offer, 0, serial, 0) + request(SURFACE, 1, 0, 0, 0)
                         + request(SURFACE, 6) + request(LAYER, 7) + request(SURFACE, 0)
                         + request(DISPLAY, 0, UNMAPPED))
        elif obj == UNMAPPED:
            break
    return result


def read_uris(reader):
    data = bytearray()
    # A cold sender may take longer to start. Once bytes arrive, tighten the
    # deadline just once so a trickling or stalled list cannot extend the wait.
    deadline = time.monotonic() + 0.220
    while len(data) < 65536:
        left = deadline - time.monotonic()
        if left <= 0 or not select.select([reader], [], [], left)[0]:
            break
        part = reader.read(min(8192, 65536 - len(data)))
        if not part:
            return parse_uris(data)
        if not data:
            deadline = min(deadline, time.monotonic() + 0.085)
        data.extend(part)
    # A timeout and the size cap can both split a local path in the middle.
    del data[data.rfind(b"\n") + 1:]
    return parse_uris(data)


def parse_uris(data):
    return [s.decode("utf-8", "replace") for s in data.splitlines() if s and not s.startswith(b"#")]


def inspect_offer(x, y):
    path = os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"])
    r, w = os.pipe()
    with os.fdopen(r, "rb", buffering=0) as reader:
        with os.fdopen(w, "wb", buffering=0) as writer, socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(0.06)
            sock.connect(path)
            formats = probe(sock, x, y, writer.fileno())
        # The entire Wayland connection is gone before we even read URI bytes.
        return formats, read_uris(reader) if formats and URI_LIST in formats else []
