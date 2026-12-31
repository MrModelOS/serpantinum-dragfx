"""Only the visual items leave the bridge. The optional raster path stays local."""

from colorsys import hsv_to_rgb
from functools import lru_cache
from itertools import islice
import os
import re
import stat
from urllib.parse import unquote_to_bytes
from zlib import crc32

from packs import pack_effect


def _index(groups):
    return {value: kind for kind, values in groups.items() for value in values.split()}


# Prefer the creative format to its container (e.g. Krita, OOXML and 3MF are ZIPs).
EXTENSIONS = _index({
    "text": "txt text log rst rtf odt ott doc docx docm dotx pages wps org tex adoc asciidoc typ nfo",
    "markdown": "md markdown mdx mdown mdwn mkd mkdn mkdown mdtxt mdtext rmd qmd livemd",
    "pdf": "pdf",
    "sheet": "csv tsv ods ots xls xlsx xlsm xlsb numbers",
    "slides": "odp otp ppt pptx pptm pps ppsx",
    "book": "epub mobi azw azw3 fb2 djvu djv cbz cbr chm",
    "archive": "zip 7z tar gz bz2 zst tgz tbz tbz2 txz tzst tlz xz rar cab lz lz4 lzma br arj ace cpio lzh zipx",
    "image": "png jpg jpeg jpe jfif webp gif bmp avif heic heif tiff tif ico jxl dng nef arw cr2 cr3 raf exr hdr",
    "paint": "psd psb kra krz xcf ora clip sai sai2 procreate afphoto ase aseprite pdn csp",
    "vector": "svg svgz eps ai cdr odg fig sketch afdesign inkscape vsdx",
    "audio": "mp3 m4a aac wav ogg oga opus flac mid midi wma aiff aif alac ac3 mka flp als aup aup3 rpp mmp mmpz",
    "video": "mp4 webm mkv mov avi mpeg mpg m4v ogv flv wmv m2ts mts 3gp vob kdenlive prproj aep drp",
    "subtitles": "srt ass ssa vtt sub sbv scc lrc",
    "code": ("c cpp cc cxx h hh hpp hxx cs py pyw pyi sh bash zsh fish ps1 js mjs cjs ts cts jsx tsx css scss sass less "
             "html htm xhtml vue svelte astro rs lua luau go sql qml java rb php swift kt kts dart ex exs pl r scala "
             "hs zig nim asm glsl hlsl wgsl frag vert gd gdshader ipynb cmake gradle diff patch nix wat"),
    "config": ("conf config cfg ini toml yaml yml env properties prefs reg service socket timer plist "
               "jsonc code-workspace editorconfig csproj fsproj sln"),
    "data": "json jsonl ndjson json5 xml db sqlite sqlite3 db3 parquet arrow feather hdf5 h5 npy npz dat avro bson msgpack",
    "font": "ttf ttc otf otc woff woff2 pfb pfa bdf pcf",
    "blender": "blend",
    "model": ("3mf obj stl gltf glb ply step stp fbx dae 3ds bbmodel usd usdz usda "
              "usdc max ma mb c4d ztl skp scad fcstd f3d iges igs dxf dwg sldprt sldasm abc vroid pmx"),
    "print": "gcode gco gcode3d bgcode gx x3g nc ngc",
    "link": "url webloc lnk shortcut",
    "mail": "eml emlx msg mbox ost pst",
    "app": "desktop appimage exe com bat cmd run app",
    "package": "deb rpm apk jar flatpak flatpakref snap pkg msi msix xpi crx vsix whl gem",
    "disk": "iso img dmg vhd vhdx vdi vmdk qcow qcow2 squashfs",
    "voxel": ("mcworld mcpack mcaddon mctemplate mcstructure mcfunction mcmeta mcskin "
              "schem schematic litematic nbt mca mcr"),
    "game": "rom nes sfc smc gb gbc gba nds n64 z64 sav godot unity unitypackage",
    "torrent": "torrent",
    "calendar": "ics ical icalendar vcs ifb",
    "key": "key pem crt cer csr p12 pfx p7b p7s pub asc gpg pgp kdbx kdb keyring",
    "map": "gpx kml kmz geojson topojson osm shp mbtiles qgs qgz",
})
NAMES = _index({
    "code": "makefile dockerfile containerfile gemfile rakefile cmakelists.txt build.gradle",
    "config": ".env .gitignore .gitattributes .gitconfig .editorconfig .bashrc .zshrc .profile .npmrc .vimrc",
    "text": "readme license copying changelog authors",
})
RASTERS = {"png", "jpg", "jpeg", "webp", "gif", "bmp"}

MIMES = _index({
    "folder": "inode/directory",
    "markdown": "text/markdown text/x-markdown text/mdx text/x-mdx text/x-gfm text/x-r-markdown application/markdown",
    "text": ("text/plain text/html text/rtf application/rtf application/msword "
             "application/vnd.oasis.opendocument.text application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "pdf": "application/pdf",
    "sheet": ("text/csv text/tab-separated-values application/vnd.ms-excel application/vnd.oasis.opendocument.spreadsheet "
              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "slides": ("application/vnd.ms-powerpoint application/vnd.oasis.opendocument.presentation "
               "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    "book": "application/epub+zip application/x-mobipocket-ebook image/vnd.djvu",
    "archive": ("application/zip application/gzip application/x-7z-compressed application/x-tar "
                "application/x-xz application/x-bzip2 application/zstd application/vnd.rar"),
    "paint": "image/vnd.adobe.photoshop image/x-xcf image/openraster application/x-krita",
    "vector": "image/svg+xml image/svg+xml-compressed application/postscript application/vnd.oasis.opendocument.graphics",
    "subtitles": "text/vtt application/x-subrip text/x-ssa",
    "code": ("text/css text/javascript application/javascript text/x-python application/x-shellscript text/x-qml "
             "text/x-diff text/x-patch text/typescript text/x-typescript text/x-rust text/x-csrc text/x-c++src "
             "application/x-ipynb+json application/x-nix"),
    "config": "application/toml application/yaml text/yaml text/x-ini",
    "data": "application/json application/xml text/xml application/vnd.sqlite3 application/x-sqlite3",
    "font": "application/font-woff application/x-font-ttf application/vnd.ms-opentype",
    "blender": "application/x-blender",
    "model": "application/sla application/vnd.ms-package.3dmanufacturing-3dmodel+xml",
    "print": "text/x-gcode application/x-gcode model/gcode",
    "link": "text/x-moz-url",
    "mail": "message/rfc822 application/mbox",
    "app": "application/x-desktop application/x-executable application/x-ms-dos-executable",
    "package": "application/java-archive application/x-rpm application/vnd.debian.binary-package application/vnd.android.package-archive",
    "disk": "application/x-cd-image application/x-iso9660-image application/x-raw-disk-image",
    "torrent": "application/x-bittorrent",
    "calendar": "text/calendar application/ics",
    "key": "application/pgp-keys application/pkix-cert application/x-pem-file application/x-pkcs12",
    "map": "application/geo+json application/gpx+xml application/vnd.google-earth.kml+xml",
    "file": "text/uri-list application/vnd.portal.filetransfer",
})
GENERIC_ICONS = _index({
    "text": "text-x-generic x-office-document",
    "sheet": "x-office-spreadsheet",
    "slides": "x-office-presentation",
    "vector": "x-office-drawing",
    "calendar": "x-office-calendar",
    "image": "image-x-generic",
    "video": "video-x-generic",
    "audio": "audio-x-generic",
    "font": "font-x-generic",
    "app": "application-x-executable",
    "code": "text-x-script",
    "archive": "package-x-generic",
})


def _mime_kind(mime):
    kind = MIMES.get(mime)
    if kind:
        return kind
    family, _, subtype = mime.partition("/")
    if family in ("image", "video", "audio", "font", "model") and re.fullmatch(r"[\w.+-]+", subtype):
        return family


def _records(roots, filename):
    for root in roots:
        if not os.path.isabs(root):
            continue
        try:
            with open(os.path.join(root, "mime", filename), encoding="utf-8", errors="replace") as stream:
                for line in stream:
                    if not line.startswith("#"):
                        yield line.rstrip().split(":")
        except OSError:
            continue


@lru_cache(maxsize=1)
def _registry(roots):
    """Index shared-mime-info once, on the first unfamiliar suffix. No file sniffing."""
    suffixes = {}
    for fields in _records(roots, "globs2"):
        if len(fields) < 3 or not fields[2].startswith("*."):
            continue
        weight, mime, glob = fields[:3]
        if not weight.isdecimal() or len(weight) > 3:
            continue
        suffix = glob[2:]
        exact = suffix if "cs" in fields[3:] else None
        suffixes.setdefault(suffix.lower(), []).append((int(weight), exact, mime))
    icons = {}
    generic = {}
    for source, target in (("icons", icons), ("generic-icons", generic)):
        for fields in _records(roots, source):
            if len(fields) >= 2:
                mime, icon = fields[:2]
                safe = len(fields) == 2 and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}", icon)
                target.setdefault(mime, icon if safe else None)
    return suffixes, icons, generic


def _registered_type(name):
    home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    suffixes, icons, generic = _registry((home, *dirs.split(":")))
    # Prefer higher weights, then the longest matching compound suffix.
    mime = None
    best = -1
    while "." in name:
        name = name.partition(".")[2]
        for weight, exact, candidate in suffixes.get(name.lower(), ()):
            if weight > best and (exact is None or exact == name):
                best, mime = weight, candidate
    kind = _mime_kind(mime) if mime else None
    if not kind:
        kind = GENERIC_ICONS.get(generic.get(mime))
    if not kind and mime and mime.startswith("text/"):
        kind = "text"
    icon = icons.get(mime) or generic.get(mime)
    # Freedesktop themes normally name the icon after the registered MIME
    # type, even if the package didn't supply an explicit <icon> alias.
    if mime and mime not in icons and not icon and re.fullmatch(r"[a-z]{1,16}/[a-z0-9][a-z0-9_+-]{0,78}", mime):
        icon = mime.replace("/", "-")
    return kind, icon


def _file_item(name, ext):
    lower = name.lower()
    kind = NAMES.get(lower)
    if kind:
        return {"kind": kind}
    if not ext:
        return {"kind": "file"}
    if lower.endswith((".pkg.tar.zst", ".pkg.tar.xz", ".pkg.tar.gz", ".pkg.tar")):
        return {"kind": "package"}
    kind = EXTENSIONS.get(ext)
    if kind:
        return {"kind": kind}
    if ext.startswith("blend") and re.fullmatch(r"blend[0-9]+", ext):
        return {"kind": "blender"}
    item = pack_effect(ext)
    if item is not None:
        return item
    kind, icon = _registered_type(name)
    if kind and kind != "file":
        return {"kind": kind}

    # Send a colour and a six-bit sprite variant, never the offered suffix.
    seed = crc32(os.fsencode(ext))
    rgb = hsv_to_rgb((seed % 360) / 360, 0.48, 0.96)
    item = {"kind": "file", "accent": "#%02x%02x%02x" % tuple(round(c * 255) for c in rgb),
            "mark": seed >> 26}
    if icon:
        item["icon"] = icon
    return item


FOLDERS = {
    "MUSIC": ("folderMusic", "music", "музыка"),
    "DOWNLOAD": ("folderDownloads", "downloads", "загрузки"),
    "PICTURES": ("folderPictures", "pictures", "изображения"),
}


@lru_cache(maxsize=1)
def _user_dirs(config, home):
    # user-dirs.dirs is shell syntax. Accept only quoted literal paths and the
    # standard leading $HOME token; never source the file or expand other variables.
    paths = {}
    try:
        with open(os.path.join(config, "user-dirs.dirs"), encoding="utf-8", errors="surrogateescape") as stream:
            for line in stream:
                match = re.fullmatch(r'\s*XDG_(MUSIC|DOWNLOAD|PICTURES)_DIR\s*=\s*'
                                     r'"(\$HOME)?((?:[^"\\$`]|\\.)*)"\s*(?:#.*)?', line)
                if not match:
                    continue
                key, relative, value = match.groups()
                value = re.sub(r'\\(["\\$`])', r'\1', value)
                if value.startswith("/") or not value:
                    # An entry pointing to HOME disables that directory and its fallback.
                    paths[key] = os.path.normpath((home if relative else "") + value)
    except OSError:
        pass
    configured = {path: FOLDERS[key][0] for key, path in paths.items()}
    fallback = {name: kind for key, (kind, *names) in FOLDERS.items() if key not in paths for name in names}
    return configured, fallback


def _folder_kind(path):
    name = os.fsdecode(path)
    home = os.path.normpath(os.path.expanduser("~"))
    if name == home or name == "/":
        return "folder"
    config = os.environ.get("XDG_CONFIG_HOME", "")
    if not os.path.isabs(config):
        config = os.path.join(home, ".config")
    configured, fallback = _user_dirs(config, home)
    return configured.get(name) or fallback.get(os.path.basename(name).casefold(), "folder")


def _local_mode(path, directories):
    # lstat alone would still follow symlinks in intermediate components.
    # Siblings in a selection normally share all of these directories.
    offset = path.find(b"/", 1)
    try:
        while offset != -1:
            parent = path[:offset]
            if parent not in directories:
                if not stat.S_ISDIR(os.lstat(parent).st_mode):
                    return 0
                directories.add(parent)
            offset = path.find(b"/", offset + 1)
        return os.lstat(path).st_mode
    except OSError:
        return None


def _uri_item(url, first, directories):
    scheme = url.partition(":")[0].lower()
    if scheme in ("http", "https", "mailto", "magnet"):
        return {"kind": {"mailto": "mail", "magnet": "torrent"}.get(scheme, "link")}, None

    # Accept only local absolute file URIs. Never hand a host, query, portal key
    # or arbitrary URL to stat or the optional decoder.
    prefix = next((p for p in ("file:///", "file://localhost/") if url[:len(p)].lower() == p), None)
    if not prefix or "?" in url or "#" in url or re.search(r"%(?![a-fA-F0-9]{2})", url):
        return {"kind": "file"}, None
    path = unquote_to_bytes(url[len(prefix) - 1:])
    if len(path) >= 4096 or b"\x00" in path or path.startswith(b"//") or b".." in path.split(b"/"):
        return {"kind": "file"}, None
    folder_hint = path.endswith(b"/")
    if folder_hint:
        path = path.rstrip(b"/") or b"/"
    mode = _local_mode(path, directories)
    if (mode is not None and stat.S_ISDIR(mode)) or (folder_hint and mode is None):
        return {"kind": _folder_kind(os.path.normpath(path))}, None
    if folder_hint:
        return {"kind": "folder"}, None

    name = os.fsdecode(os.path.basename(path))
    stem, suffix = os.path.splitext(name)
    ext = suffix[1:].lower()
    if ext in ("part", "crdownload", "partial"):
        return _file_item(stem, os.path.splitext(stem)[1][1:].lower()), None
    item = _file_item(name, ext)
    if first and item["kind"] == "image" and ext in RASTERS and (mode is None or stat.S_ISREG(mode)):
        return item, path
    return item, None


def describe(formats, urls):
    if urls:
        items = []
        directories = set()
        path = None
        for index, url in enumerate(islice(urls, 12)):
            item, raster = _uri_item(url, index == 0, directories)
            if index == 0:
                path = raster
            if item not in items:
                items.append(item)
                if len(items) == 5:
                    break
        return items, path

    # These are alternative representations of one thing, not a selection.
    # Do not interpret arbitrary private MIME strings as filenames or icons.
    kinds = set()
    for raw in formats or ():
        try:
            mime = raw.partition(b";")[0].strip().decode("ascii").lower()
        except UnicodeDecodeError:
            continue
        kind = _mime_kind(mime)
        if kind:
            kinds.add(kind)
    for kind in ("paint", "blender", "vector", "image", "video", "audio", "model", "font", "link", "pdf",
                 "markdown", "book", "sheet", "slides", "calendar", "mail", "map", "key", "torrent",
                 "subtitles", "print", "code", "config", "data", "package", "app", "disk",
                 "archive", "folder", "file", "text"):
        if kind in kinds:
            return [{"kind": kind}], None
    return [], None


def photo_palette(path):
    """Optional first-frame raster, not an unrestricted file:// URL in the shell."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return []
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > 20 * 1024 * 1024:
                return []
            with Image.open(stream, formats=("JPEG", "PNG", "GIF", "WEBP", "BMP")) as source:
                if source.width * source.height > 24000000:
                    return []
                source.thumbnail((128, 128))
                icon = ImageOps.exif_transpose(source).convert("RGBA")
        # Sample only opaque pixels, including from images with transparent padding.
        colors = icon.quantize(8).convert("RGBA").getcolors()
        return ["#%02x%02x%02x" % (r, g, b) for _, (r, g, b, a) in sorted(colors, reverse=True) if a > 160]
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return []
