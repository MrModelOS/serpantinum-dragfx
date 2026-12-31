"""Local, data-only Drag FX packs. Never use an offered suffix as a path."""

from functools import lru_cache
from heapq import nsmallest
import json
import os
import re
import stat


_KINDS = frozenset("""
    folder folderMusic folderDownloads folderPictures text markdown pdf sheet slides book
    archive image paint vector audio video subtitles code config data font model
    blender voxel print link mail app package disk game torrent calendar key map file
""".split())
_EXTENSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_+-]{0,31}")
_MAX_BYTES = 32 * 1024
_MAX_PACKS = 16
_MAX_EFFECTS = 64
_MAX_EXTENSIONS = 16


def _extension(value):
    return isinstance(value, str) and _EXTENSION.fullmatch(value)


def _add_effect(index, rule):
    if not isinstance(rule, dict) or not rule.keys() <= {"extensions", "effect", "color", "sprite"}:
        return
    kind = rule.get("effect")
    extensions = rule.get("extensions")
    if not isinstance(kind, str) or kind not in _KINDS:
        return
    if not isinstance(extensions, list) or not 1 <= len(extensions) <= _MAX_EXTENSIONS:
        return
    if not all(map(_extension, extensions)):
        return

    item = {"kind": kind}
    if "color" in rule:
        color = rule["color"]
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            return
        item["accent"] = color
    if "sprite" in rule:
        rows = rule["sprite"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
            return
        for row in rows:
            if not isinstance(row, str) or not re.fullmatch(r"[.*#W]{1,16}", row) or len(row) != len(rows[0]):
                return
        item["pattern"] = rows
    for ext in extensions:
        index.setdefault(ext.lower(), item)


def _load_pack(directory, name, index):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_BYTES:
                return
            data = stream.read(_MAX_BYTES + 1)
        if len(data) > _MAX_BYTES:
            return
        pack = json.loads(data.decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return
    if not isinstance(pack, dict) or type(pack.get("version")) is not int or pack["version"] != 1:
        return
    effects = pack.get("effects")
    if isinstance(effects, list) and len(effects) <= _MAX_EFFECTS:
        for rule in effects:
            _add_effect(index, rule)


@lru_cache(maxsize=1)
def _packs(home):
    index = {}
    if not os.path.isabs(home):
        return index
    # Pin each directory below the config root; replacing it with a symlink
    # during discovery cannot redirect a later open outside the pack folder.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        directory = os.open(home, flags)
        try:
            for part in ("serpantinum", "plugins", "mrmodel.dragfx", "packs"):
                child = os.open(part, flags, dir_fd=directory)
                os.close(directory)
                directory = child
            with os.scandir(directory) as entries:
                names = nsmallest(_MAX_PACKS, (entry.name for entry in entries
                                               if entry.name.endswith(".json") and entry.is_file(follow_symlinks=False)))
            for name in names:
                _load_pack(directory, name, index)
        finally:
            os.close(directory)
    except OSError:
        return {}
    return index


def pack_effect(ext):
    """Look up a lowercase extension after built-ins. Returned items are shared."""
    if not _extension(ext):
        return None
    home = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return _packs(home).get(ext)
