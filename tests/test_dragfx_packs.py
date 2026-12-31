import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from material import describe
from packs import pack_effect
sys.path.pop(0)


class DragPacks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=tmp.name, XDG_DATA_HOME=tmp.name, XDG_DATA_DIRS=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.packs = self.root / "serpantinum/plugins/mrmodel.dragfx/packs"
        self.packs.mkdir(parents=True)

    def write_pack(self, name, effects, version=1):
        data = {"version": version, "effects": effects}
        (self.packs / name).write_text(json.dumps(data), encoding="utf-8")

    def test_custom_sprite_reaches_describe_and_mixes_with_builtins(self):
        bell = ["....##....", "...#WW#...", "..#W***#..", "..#W***#..",
                ".#******#.", "#********#", ".########.", "....**...."]
        self.write_pack("Звон.json", [{"extensions": ["bellmix", "ChimeFX"], "effect": "audio",
                                      "color": "#FFb743", "sprite": bell}])
        urls = ["file:///private/session.BELLMIX", "file:///another.chimefx", "file:///report.pdf"]
        items, path = describe(set(), urls)
        self.assertIsNone(path)
        self.assertEqual(items, [{"kind": "audio", "accent": "#FFb743", "pattern": bell}, {"kind": "pdf"}])

    def test_packs_cannot_override_builtin_formats_or_enable_photo_reads(self):
        self.write_pack("themes.json", [
            {"extensions": ["txt", "zip", "png"], "effect": "video"},
            {"extensions": ["untrustedphoto"], "effect": "image"},
        ])
        picture = self.root / "private.untrustedphoto"
        picture.write_bytes(b"not a photo")
        self.assertEqual(describe(set(), [picture.as_uri()]), ([{"kind": "image"}], None))
        urls = ["file:///a.txt", "file:///a.zip", "file:///a.png"]
        self.assertEqual(describe(set(), urls), ([{"kind": "text"}, {"kind": "archive"}, {"kind": "image"}], None))
        self.assertEqual(describe(set(), ["file://other/private.untrustedphoto"]), ([{"kind": "file"}], None))
        self.assertEqual(describe({b"application/x-untrustedphoto"}, []), ([], None))

    def test_custom_checklist_keeps_native_markdown_reserved(self):
        self.write_pack("notes.json", [
            {"extensions": ["md"], "effect": "image"},
            {"extensions": ["fieldnotes"], "effect": "markdown", "color": "#1188FF"},
        ])
        self.assertEqual(describe(set(), ["file:///README.md", "file:///test.fieldnotes"]),
                         ([{"kind": "markdown"}, {"kind": "markdown", "accent": "#1188FF"}], None))

    def test_first_valid_rule_wins_until_restart(self):
        self.write_pack("later.json", [{"extensions": ["orbitfx"], "effect": "folderMusic"}])
        self.write_pack("first.json", [
            {"extensions": ["orbitfx"], "effect": "invalid"},
            {"extensions": ["OrbitFX"], "effect": "voxel"},
            {"extensions": ["orbitfx"], "effect": "blender"},
        ])
        self.assertEqual(pack_effect("orbitfx"), {"kind": "voxel"})
        (self.packs / "first.json").unlink()
        self.assertEqual(pack_effect("orbitfx"), {"kind": "voxel"})
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root / "different-profile")):
            self.assertIsNone(pack_effect("orbitfx"))

    def test_invalid_rules_do_not_hide_valid_neighbors(self):
        bad = [
            {"effect": []}, {"effect": "../music"}, {"effect": "constructor"},
            {"color": "red"}, {"color": "#abcd"}, {"color": 1}, {"color": "#fff000\n"},
            {"sprite": None}, {"sprite": []}, {"sprite": [""]}, {"sprite": [5]}, {"sprite": "**"},
            {"sprite": ["#", ".."]}, {"sprite": ["*"] * 17}, {"sprite": ["*" * 17]},
            {"sprite": ["WWX"]}, {"sprite": ["https://site"]}, {"icon": "file:///private"},
            {"script": "run()"}, {"extensions": "bad"}, {"extensions": ["bad", None]},
            {"extensions": ["bad", "../s"]}, {"extensions": ["bad"] * 17},
        ]
        rules = [{"extensions": ["bad"], "effect": "game", **override} for override in bad]
        rules.extend([None, 42, {"extensions": ["good"], "effect": "folderPictures", "sprite": ["*"]}])
        self.write_pack("mixed.json", rules)
        self.assertIsNone(pack_effect("bad"))
        self.assertEqual(pack_effect("good"), {"kind": "folderPictures", "pattern": ["*"]})
        for suffix in (None, [], 5, "", "bad.name", "../s", "é", "\udcff", "x\x00", "a" * 20000):
            with self.subTest(suffix=repr(suffix)[:40]):
                self.assertIsNone(pack_effect(suffix))

    def test_invalid_documents_and_nonregular_files_are_skipped(self):
        rule = {"extensions": ["bad"], "effect": "app"}
        self.write_pack("old.json", [rule], 0)
        self.write_pack("bool.json", [rule], True)
        self.write_pack("wrong.json", rule)
        self.write_pack("crowded.json", [rule] * 65)
        self.write_pack("large.json", [rule])
        with (self.packs / "large.json").open("ab") as stream:
            stream.write(b" " * 32768)
        (self.packs / "broken.json").write_bytes(b"\xff")
        (self.packs / "deep.json").write_bytes(b"[" * 3000 + b"]" * 3000)
        (self.packs / "subdir.json").mkdir()
        self.write_pack("subdir.json/nested.json", [rule])
        os.mkfifo(self.packs / "pipe.json")
        self.write_pack(self.root / "outside.json", [rule])
        (self.packs / "alias.json").symlink_to(self.root / "outside.json")
        self.write_pack("valid.json", [{"extensions": ["good"], "effect": "blender"}])
        self.assertIsNone(pack_effect("bad"))
        self.assertEqual(pack_effect("good"), {"kind": "blender"})

    def test_redirected_pack_directory_is_not_followed(self):
        self.write_pack("outside.json", [{"extensions": ["outside"], "effect": "code"}])
        moved = self.root / "elsewhere"
        self.packs.parent.rename(moved)
        self.packs.parent.symlink_to(moved)
        self.assertIsNone(pack_effect("outside"))
