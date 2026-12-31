import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from material import describe, photo_palette
from offer import read_uris
sys.path.pop(0)


class DragVisuals(unittest.TestCase):
    def test_document_and_creative_formats(self):
        for kind, suffixes in {
            "text": "txt docx odt typ", "markdown": "md MD Markdown mdx mdown mkdn Rmd qmd md.part",
            "pdf": "PDF", "sheet": "csv xlsx", "slides": "pptx odp",
            "book": "epub fb2", "archive": "TAR.GZ zip", "image": "heic", "paint": "kra psd xcf",
            "vector": "SvG ai", "audio": "ogg flp", "video": "mkv kdenlive", "subtitles": "srt",
            "code": "qml rs", "config": "conf toml", "data": "json sqlite", "font": "woff2",
            "model": "3MF STL stl.part obj glB bbmodel", "print": "gcode bgcode",
            "blender": "blend BLEND1 blend2 blend12.partial",
            "voxel": "mcworld MCpack mcaddon schematic schem.crdownload litematic.part mcstructure mca",
            "link": "url", "mail": "eml", "app": "desktop AppImage", "package": "pkg.tar.zst jar rpm",
            "disk": "iso", "game": "nes sav godot unity", "torrent": "torrent", "calendar": "ics",
            "key": "pem", "map": "gpx",
        }.items():
            for suffix in suffixes.split():
                with self.subTest(suffix=suffix):
                    url = "file:///Minato-PETG-0.2mm-9h12m." + suffix
                    self.assertEqual(describe({b"text/plain", b"text/uri-list"}, [url]), ([{"kind": kind}], None))

    def test_markdown_and_plain_text_keep_separate_trails(self):
        items, path = describe({b"text/plain"}, ["file:///notes.txt", "file:///README%2EmD", "file:///draft.mdx"])
        self.assertEqual(items, [{"kind": "text"}, {"kind": "markdown"}])
        self.assertIsNone(path)
        for mime in (b"text/markdown; charset=UTF-8", b"text/x-markdown", b"text/mdx"):
            self.assertEqual(describe({b"text/plain", b"text/html", mime}, []), ([{"kind": "markdown"}], None))

    def test_source_patches_and_project_settings_are_not_generic_files(self):
        items, _ = describe(set(), ["file:///update.patch", "file:///view.wgsl", "file:///api.pyi",
                                    "file:///ui.code-workspace", "file:///settings.jsonc", "file:///src.TZST"])
        self.assertEqual(items, [{"kind": "code"}, {"kind": "config"}, {"kind": "archive"}])
        self.assertEqual(describe({b"text/plain", b"text/x-diff"}, []), ([{"kind": "code"}], None))

    def test_directories_hidden_files_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp):
            directory = Path(tmp) / "папка.jpg"
            directory.mkdir()
            alias = Path(tmp) / "alias"
            alias.symlink_to(directory)
            image_alias = directory / "alias.png"
            image_alias.symlink_to(directory / "source.png")
            for name in ("notes", ".hidden", ".png", ".env", ".private.txt", "Makefile"):
                (directory / name).touch()

            for resource, kind in [(directory, "folder"), (directory / "notes", "file"),
                                   (directory / ".hidden", "file"), (directory / ".png", "file"),
                                   (directory / ".env", "config"), (directory / ".private.txt", "text"),
                                   (directory / "Makefile", "code"), (alias, "file")]:
                with self.subTest(resource=resource):
                    self.assertEqual(describe(set(), [resource.as_uri()]), ([{"kind": kind}], None))
            self.assertIsNone(describe(set(), [image_alias.as_uri()])[1])
            self.assertIsNone(describe(set(), [(alias / "private.png").as_uri()])[1])
            self.assertEqual(describe(set(), ["file:///absent.docx/"]), ([{"kind": "folder"}], None))

    def test_user_dirs_are_literal_local_paths_and_home_disables_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp, XDG_CONFIG_HOME=tmp):
            home = Path(tmp)
            music = home / 'My "songs"'
            pictures = home / "Photos"
            for directory in (music, pictures, home / "Downloads", home / "Music"):
                directory.mkdir()
            (home / "user-dirs.dirs").write_text(
                'XDG_MUSIC_DIR="$HOME/My \\"songs\\""\n'
                'XDG_DOWNLOAD_DIR="$HOME/"\n'
                f'XDG_PICTURES_DIR="{pictures}"\n')
            urls = [music.as_uri(), pictures.as_uri() + "/", (home / "scene.blend").as_uri(),
                    (home / "world.mcworld").as_uri(), home.as_uri()]
            kinds = ("folderMusic", "folderPictures", "blender", "voxel", "folder")
            self.assertEqual(describe(set(), urls), ([{"kind": k} for k in kinds], None))
            for name in ("Downloads", "Загрузки", "Music"):
                self.assertEqual(describe(set(), [(home / name).as_uri() + "/"]), ([{"kind": "folder"}], None))

    def test_folder_names_only_match_whole_local_directories(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp, XDG_CONFIG_HOME=""):
            home = Path(tmp)
            config = home / ".config"
            config.mkdir()
            (config / "user-dirs.dirs").write_text(
                'XDG_MUSIC_DIR="$HOME/$(touch unwanted)"\n'
                'XDG_PICTURES_DIR="$HOME/Album"\n')
            (home / "Music").symlink_to(config)
            for name, kind in (("Album", "folderPictures"), ("Музыка", "folderMusic"),
                               ("Downloads", "folderDownloads"), ("Загрузки", "folderDownloads"),
                               ("Music archive", "folder"), ("Music", "folder"), ("Music/Downloads", "folder")):
                with self.subTest(name=name):
                    self.assertEqual(describe(set(), [(home / name).as_uri() + "/"]), ([{"kind": kind}], None))
            self.assertEqual(describe(set(), ["file://other.local/Music/"]), ([{"kind": "file"}], None))

    def test_configured_folder_wins_over_name_and_home_is_never_special(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "Music"
            home.mkdir()
            (home / "user-dirs.dirs").write_text('XDG_PICTURES_DIR="$HOME/Downloads"\n')
            with patch.dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home)):
                urls = [home.as_uri(), (home / "Downloads").as_uri() + "/"]
                self.assertEqual(describe(set(), urls), ([{"kind": "folder"}, {"kind": "folderPictures"}], None))

    def test_mixed_selection_preserves_order_and_only_first_raster(self):
        name = "картина #42.JpG"
        picture = "file://localhost/" + quote(name)
        urls = ["file:///a.py", "file:///b.qml", picture, "file:///x.png", "file:///a.kra",
                "file:///b.ogg", "file:///a.pdf", "file:///b.epub"]
        items = [{"kind": k} for k in ("code", "image", "paint", "audio", "pdf")]
        self.assertEqual(describe({b"image/png"}, urls), (items, None))
        self.assertEqual(describe(set(), [picture, "file:///a.txt"]),
                         ([{"kind": "image"}, {"kind": "text"}], ("/" + name).encode()))
        self.assertEqual(describe(set(), [picture] * 12 + ["file:///a.txt"]),
                         ([{"kind": "image"}], ("/" + name).encode()))

    def test_pack_precedes_registry_but_cannot_enable_raster_decoding_or_override_builtins(self):
        effect = {"kind": "image", "accent": "#2277ff", "pattern": ["**", "**"]}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_DATA_HOME=tmp, XDG_DATA_DIRS=tmp):
            mime = Path(tmp) / "mime"
            mime.mkdir()
            (mime / "globs2").write_text("50:audio/x-custom:*.customfx\n")
            with patch("material.pack_effect", return_value=effect) as lookup:
                urls = ["file:///a.CUSTOMFX", "file:///b.blend9", "file:///c.mcworld", "file:///d.stl"]
                expected = [effect, {"kind": "blender"}, {"kind": "voxel"}, {"kind": "model"}]
                self.assertEqual(describe(set(), urls), (expected, None))
                lookup.assert_called_once_with("customfx")

    @patch("material.pack_effect", new=lambda ext: None)
    def test_uses_registered_types_and_only_explicit_safe_icon_names(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_DATA_HOME=tmp, XDG_DATA_DIRS=tmp + "/other"):
            mime = Path(tmp) / "mime"
            mime.mkdir()
            (mime / "globs2").write_text(
                "50:image/x-custom-renderer:*.xyzrender\n"
                "50:application/x-project:*.xyzproject\n"
                "50:application/x-orbit-scene:*.orbscene\n"
                "50:application/x-report:*.report.xyzproject\n"
                "50:application/x-private:*.secretext\n"
                "50:application/x-path:*.pathattack\n"
                "50:application/x-uri:*.uriattack\n"
                "50:application/x-unsafe:*.unsafe\n")
            (mime / "generic-icons").write_text("application/x-report:x-office-spreadsheet\n")
            (mime / "icons").write_text(
                "application/x-project:studio-notebook\n"
                "application/x-path:../../private.png\n"
                "application/x-uri:file:///etc/passwd\n"
                "application/x-unsafe:icon;command\n")
            urls = ["file:///test.XYZRender", "file:///secret.report.xyzproject", "file:///secret.xyzproject"]
            items, path = describe(set(), urls)
            self.assertIsNone(path)
            self.assertEqual(items[:2], [{"kind": "image"}, {"kind": "sheet"}])
            self.assertEqual(items[2].get("icon"), "studio-notebook")
            scenes, _ = describe(set(), ["file:///sample.orbscene"])
            self.assertEqual(scenes[0].get("icon"), "application-x-orbit-scene")
            self.assertEqual(set(items[2]), {"kind", "accent", "icon", "mark"})
            self.assertEqual(items[2]["kind"], "file")
            self.assertRegex(items[2]["accent"], r"^#[0-9a-f]{6}$")
            for suffix in ("pathattack", "uriattack", "unsafe", "secretext", "notregistered", "xxx%22%3Binject"):
                with self.subTest(suffix=suffix):
                    first, path = describe(set(), ["file:///do-not-copy." + suffix])
                    self.assertIsNone(path)
                    self.assertEqual(first[0]["kind"], "file")
                    self.assertRegex(first[0]["accent"], r"^#[0-9a-f]{6}$")
                    if suffix == "secretext":
                        self.assertEqual(first[0].get("icon"), "application-x-private")
                        self.assertEqual(set(first[0]), {"kind", "accent", "icon", "mark"})
                    else:
                        self.assertEqual(set(first[0]), {"kind", "accent", "mark"})
                    self.assertEqual(describe(set(), ["file:///other." + suffix.upper()]), (first, None))
            mixed, _ = describe(set(), ["file:///a.secretext", "file:///b.secretext", "file:///a.notregistered"])
            self.assertEqual(len(mixed), 2)
            self.assertNotEqual(mixed[0]["mark"], mixed[1]["mark"])
            self.assertTrue(all(0 <= item["mark"] < 64 for item in mixed))

    def test_prefers_specific_offers_to_text_without_interpreting_private_binary_formats(self):
        for mime, kind in [(b"image/png", "image"), (b"image/svg+xml", "vector"), (b"application/pdf", "pdf"),
                           (b"application/x-blender", "blender"), (b"text/csv", "sheet"), (b"text/x-moz-url", "link"),
                           (b"text/plain;charset=utf-8", "text"), (b"application/vnd.portal.filetransfer", "file")]:
            with self.subTest(mime=mime):
                self.assertEqual(describe({b"text/html", b"text/plain", mime}, []), ([{"kind": kind}], None))
        for formats in (None, set(), {b"application/x-custom"}, {b"application/octet-stream"},
                        {b"application/x-gtk-local-dnd", b"secret.png", b"\xff"}):
            self.assertEqual(describe(formats, []), ([], None))

    def test_remote_or_malformed_urls_never_supply_rasters(self):
        for url in ("file://other.local/x.png", "file://localhost@evil/x.png", "file:///x.png?arg=secret",
                    "file:///x%00.png", "file:///x%xx.png", "qrc:/x.png", "file:////other.local/x.png", "file:///x.png#fragment",
                    "data:image/png;base64,abc", "file:///a/%2e%2e/x.png", "file:///%2Fserver/x.png"):
            with self.subTest(url=url):
                self.assertEqual(describe({b"text/uri-list"}, [url]), ([{"kind": "file"}], None))
        self.assertEqual(describe(set(), ["https://site/x.png"]), ([{"kind": "link"}], None))
        self.assertIsNone(describe(set(), ["file:///x.png.part"])[1])

    def test_uri_stream_filters_comments_and_drops_incomplete_lines(self):
        r, w = os.pipe()
        with os.fdopen(r, "rb", buffering=0) as reader, os.fdopen(w, "wb", buffering=0) as writer:
            writer.write(b"#comment\r\n\r\nfile:///Some%20Name.png\r\nfile:///partial.png")
            # Keep the pipe open: a timed out client must not make us open a truncated path.
            self.assertEqual(read_uris(reader), ["file:///Some%20Name.png"])

    def test_only_opaque_colors_leave_the_image_decoder(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            asset = directory / "picture.png"
            source = Image.new("RGBA", (640, 320), (60, 154, 207, 255))
            source.paste((175, 0, 100, 0), (0, 0, 320, 320))
            metadata = Image.Exif()
            metadata[0x010E] = "private caption"
            source.save(asset, exif=metadata)
            self.assertEqual(photo_palette(asset), ["#3c9acf"])
            alias = directory / "link.png"
            alias.symlink_to(asset)
            bad = directory / "bad.png"
            bad.write_bytes(b"not an image")
            fifo = directory / "stream.png"
            os.mkfifo(fifo)
            for path in (alias, bad, fifo, directory / "missing.png"):
                with self.subTest(path=path):
                    self.assertEqual(photo_palette(path), [])
