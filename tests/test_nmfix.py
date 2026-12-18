"""Tests on made-up disks. No part of the game is needed or used.

A made-up "side" is a formatted disk full of random bytes, except at the places of the fixes, which hold the bytes the
original has there. Its sha256 is then entered as a known disk for the length of a test.

Where the program keeps only the sha256 of the original bytes of a place, the tests cannot know those bytes. For such a
place they make up original bytes, and use a copy of the table of fixes in which that place holds their sha256 instead.
"""
import dataclasses
import hashlib
import io
import os
import random
import re
import tempfile
import unittest
from unittest import mock

from nmfix import cli, fixes as fixes_module, g64, patcher
from nmfix.fixes import KNOWN_DISKS
from c64re.testdisk import DiskMaker

REPOSITORY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL_FIXES = fixes_module.FIXES
MADE_UP = {}            # (side, track, sector, position) -> the made-up original bytes of a place kept as a sha256
MADE_UP_AROUND = {}     # the same key -> the made-up bytes (before, after) a place that also checks the run around it


def _stand_in(place):
    key = (place.side, place.track, place.sector, place.position)
    if getattr(place, "around_sha256", None):
        # The bytes around the place are known only by their sha256: make some up, and the sha256 to go with them.
        # They are made up for the whole sector, so that two places whose runs share bytes agree on them.
        made = hashlib.shake_256(repr(("around", place.side, place.track, place.sector)).encode()).digest(256)
        end = place.position + place.size
        before, after = made[place.position - place.before:place.position], made[end:end + place.after]
        MADE_UP_AROUND[key] = (before, after)
        return dataclasses.replace(place, around_sha256=hashlib.sha256(before + place.old + after).hexdigest())
    if place.old is not None:
        return place
    data = hashlib.sha256(repr(key).encode()).digest()[:place.size]
    data = data + bytes(place.size - len(data))
    assert data != place.new
    MADE_UP[key] = data
    return dataclasses.replace(place, old_sha256=hashlib.sha256(data).hexdigest())


FIXES = tuple(dataclasses.replace(fix, places=tuple(_stand_in(p) for p in fix.places)) for fix in REAL_FIXES)
BY_NAME = {fix.name: fix for fix in FIXES}


def original(place):
    """The bytes a made-up disk holds at a place before it is fixed."""
    return place.old if place.old is not None else MADE_UP[(place.side, place.track, place.sector, place.position)]


def made_up_side(side, seed, change=None, spoil=None):
    """The image of a made-up side. `change(place)` may return other bytes for a place. `spoil(place)` may return
    "before" or "after" to change one byte on that side of a place, among the bytes that are checked around it."""
    rng = random.Random(seed)
    maker = DiskMaker(title=f"made-up side {side}", directory=False)
    sectors = {}
    for fix in FIXES:
        for place in fix.places:
            if place.side != side:
                continue
            key = (place.track, place.sector)
            if key not in sectors:
                sectors[key] = bytearray(rng.randbytes(256))
            # Saved games on the original already lack the exit: they hold the new bytes.
            data = place.new if place.alone else original(place)
            if change:
                data = change(place) or data
            sectors[key][place.position:place.position + len(data)] = data
            around = MADE_UP_AROUND.get((place.side, place.track, place.sector, place.position))
            if around:
                before, after = bytearray(around[0]), bytearray(around[1])
                where = spoil(place) if spoil else None
                if where == "before":
                    before[0] ^= 0x01
                elif where == "after":
                    after[-1] ^= 0x01
                sectors[key][place.position - len(before):place.position] = before
                sectors[key][place.position + place.size:place.position + place.size + len(after)] = after
    for track in range(1, 36):
        for sector in range(g64.usual_sectors(track)):
            maker.put(track, sector, bytes(sectors.get((track, sector), rng.randbytes(256))))
    return maker.image()


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Disks(unittest.TestCase):
    """Four made-up sides in a scratch folder, entered as the known disks."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.dir = self.folder.name
        self.paths, known = {}, {}
        for side in (1, 2, 3, 4):
            path = self.put(f"side{side}.g64", made_up_side(side, side))
            self.paths[side] = path
            known[side] = sha256(path)
        for patch in (mock.patch.dict(patcher.KNOWN_DISKS, known), mock.patch.object(patcher, "FIXES", FIXES),
                      mock.patch.object(cli, "FIXES", FIXES)):
            patch.start()
            self.addCleanup(patch.stop)
        self.before = {side: sha256(path) for side, path in self.paths.items()}

    def put(self, name, image):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(image)
        return path

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main([str(a) for a in args], out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def all_paths(self):
        return [self.paths[side] for side in (4, 2, 1, 3)]       # any order

    def assert_inputs_unchanged(self):
        for side, path in self.paths.items():
            self.assertEqual(sha256(path), self.before[side], f"input side {side} changed")

    def outputs(self, folder=None):
        found = []
        for root, _, files in os.walk(folder or self.dir):
            found += [os.path.join(root, f) for f in files if f.endswith("-fixed.g64") or folder]
        return sorted(found)

    def bytes_at(self, path, place):
        data = g64.Disk.open(path).read_sector(place.track, place.sector)
        return data[place.position:place.position + place.size]


class TestFixing(Disks):
    def test_all_fixes_change_exactly_their_bytes(self):
        code, out, err = self.run_cli(*self.all_paths())
        self.assertEqual(code, 0, err)
        self.assert_inputs_unchanged()
        for side, path in self.paths.items():
            fixed = path[:-4] + "-fixed.g64"
            before, new = g64.Disk.open(path), g64.Disk.open(fixed)
            expected = {}
            for fix in FIXES:
                for p in fix.places:
                    if p.side == side and not p.alone:
                        for i, (a, b) in enumerate(zip(original(p), p.new)):
                            if a != b:
                                expected[(p.track, p.sector, p.position + i)] = b
            found = {}
            for track in range(1, 36):
                for sector in range(g64.usual_sectors(track)):
                    a, b = before.read_sector(track, sector), new.read_sector(track, sector)
                    for i in range(256):
                        if a[i] != b[i]:
                            found[(track, sector, i)] = b[i]
            self.assertEqual(found, expected, f"side {side}")
            self.assertEqual(len(before.image), len(new.image))
        self.assertIn("wrote", out)

    def test_says_what_it_changed(self):
        code, out, _ = self.run_cli(*self.all_paths(), "--check")
        self.assertEqual(code, 0)
        for fix in FIXES:
            self.assertIn(f"{fix.name} (bug {fix.bug})", out)
        self.assertIn("saved game 1: already as fixed, left alone", out)
        self.assertIn("Checked only; nothing was written.", out)
        self.assertEqual(self.outputs(), [])

    def test_check_when_the_fixed_copies_exist(self):
        """The report is still given, and then what a run would do: stop, write nothing and end with 1."""
        code, _, err = self.run_cli(*self.all_paths())
        self.assertEqual(code, 0, err)
        written = {path: sha256(path) for path in self.outputs()}
        self.assertEqual(len(written), 4)
        code, out, err = self.run_cli(*self.all_paths(), "--check")
        self.assertEqual(code, 1)
        self.assertIn("Checked only; nothing was written.", out)
        for fix in FIXES:
            self.assertIn(f"{fix.name} (bug {fix.bug})", out)
        for path in written:
            self.assertIn(f"{path} exists already", out)
        self.assertNotIn("would write", out)
        self.assertIn("a run without --check would stop and write nothing: 4 of the fixed copies exist already", err)
        self.assertIn("add --overwrite", err)
        self.assertEqual({path: sha256(path) for path in self.outputs()}, written)
        self.assert_inputs_unchanged()
        code, out, err = self.run_cli(*self.all_paths(), "--check", "--overwrite")
        self.assertEqual((code, err), (0, ""))
        for path in written:
            self.assertIn(f"would replace {path}", out)
        self.assertEqual({path: sha256(path) for path in self.outputs()}, written)

    def test_check_with_one_copy_there_and_one_not(self):
        """A run stops for one copy that exists and then writes none, so --check must not say it would write the
        other."""
        there = self.put("side1-fixed.g64", b"an old copy")
        code, out, err = self.run_cli(self.paths[1], self.paths[3], "--check")
        self.assertEqual(code, 1)
        self.assertIn(f"{there} exists already", out)
        self.assertNotIn("would write", out)
        self.assertIn(f"{self.paths[3][:-4]}-fixed.g64 would not be written", out)
        self.assertIn("a run without --check would stop and write nothing: 1 of the fixed copies exists already", err)
        code, _, err = self.run_cli(self.paths[1], self.paths[3])
        self.assertEqual(code, 1)
        self.assertIn("Nothing was written.", err)
        self.assertEqual(self.outputs(), [there])

    def test_check_ends_as_the_run_would(self):
        """In each case --check and the run that follows it end with the same number, and --check writes nothing."""
        def nothing(folder):
            pass

        def old_copy(folder):
            os.mkdir(folder)
            with open(os.path.join(folder, "side2.g64"), "wb") as f:
                f.write(b"an old copy")

        def an_original(folder):
            os.mkdir(folder)
            with open(self.paths[2], "rb") as source, open(os.path.join(folder, "side2.g64"), "wb") as f:
                f.write(source.read())

        def a_folder_in_the_way(folder):
            os.makedirs(os.path.join(folder, "side2.g64"))

        def a_link_in_the_way(folder):
            os.mkdir(folder)
            with open(os.path.join(folder, "elsewhere"), "wb") as f:
                f.write(b"another file")
            os.symlink(os.path.join(folder, "elsewhere"), os.path.join(folder, "side2.g64"))

        def a_file_for_a_folder(folder):
            with open(folder, "wb") as f:
                f.write(b"not a folder")

        def listing(folder):
            found = []
            for root, folders, files in os.walk(folder):
                found += [os.path.join(root, name) for name in folders]
                found += [(os.path.join(root, name), sha256(os.path.join(root, name))) for name in files]
            return sorted(found, key=str)

        cases = ((nothing, (), 0), (nothing, ("--overwrite",), 0), (old_copy, (), 1), (old_copy, ("--overwrite",), 0),
                 (an_original, (), 1), (an_original, ("--overwrite",), 1), (a_folder_in_the_way, ("--overwrite",), 1),
                 (a_link_in_the_way, ("--overwrite",), 1), (a_file_for_a_folder, (), 1),
                 (a_file_for_a_folder, ("--overwrite",), 1))
        for number, (prepare, switches, expected) in enumerate(cases):
            with self.subTest(case=prepare.__name__, switches=switches):
                target = os.path.join(self.dir, f"case{number}")
                prepare(target)
                before = listing(self.dir)
                arguments = (self.paths[2], self.paths[3], "--out", target, *switches)
                checked, out, err = self.run_cli(*arguments, "--check")
                self.assertEqual(listing(self.dir), before)
                self.assertEqual(checked, expected, err)
                ran, _, run_err = self.run_cli(*arguments)
                self.assertEqual(ran, checked, run_err)
                if expected:
                    self.assertEqual(listing(self.dir), before)       # a run that is refused writes nothing either
                    self.assertNotIn("would write", out)
                    self.assertNotIn("would replace", out)
                else:
                    self.assertEqual(out.count("would write") + out.count("would replace"), 2)
        self.assert_inputs_unchanged()

    def test_check_says_where_the_copies_would_go(self):
        code, out, err = self.run_cli(self.paths[4], "--check")
        self.assertEqual(code, 0, err)
        self.assertIn(f"would write {self.paths[4][:-4]}-fixed.g64", out)
        self.assertEqual(self.outputs(), [])

    def test_into_a_folder(self):
        target = os.path.join(self.dir, "fixed")
        code, _, err = self.run_cli(*self.all_paths(), "--out", target)
        self.assertEqual(code, 0, err)
        self.assertEqual(sorted(os.listdir(target)), [f"side{s}.g64" for s in (1, 2, 3, 4)])
        self.assert_inputs_unchanged()

    def test_one_side_alone(self):
        code, out, err = self.run_cli(self.paths[4])
        self.assertEqual(code, 0, err)
        self.assertIn("hardware-repair-level", out)
        self.assertEqual(self.outputs(), [self.paths[4][:-4] + "-fixed.g64"])

    def test_the_examples_of_the_readme_one_after_the_other(self):
        """Every command line in the README that names side1.g64 to side4.g64, run in the order they stand there."""
        with open(os.path.join(REPOSITORY, "README.md")) as f:
            lines = [line.strip() for line in f if line.strip().startswith("python3 -m nmfix side")]
        self.assertGreaterEqual(len(lines), 2)
        here = os.getcwd()
        os.chdir(self.dir)
        self.addCleanup(os.chdir, here)
        for line in lines:
            with self.subTest(line=line):
                self.assertNotIn("*", line)             # a shell pattern would also match the fixed copies
                code, _, err = self.run_cli(*line.split()[3:])
                self.assertEqual(code, 0, err)
        self.assert_inputs_unchanged()

    def test_version(self):
        import contextlib
        import nmfix
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as stop:
            cli.main(["--version"])
        self.assertEqual(stop.exception.code, 0)
        self.assertEqual(out.getvalue().split()[-1], nmfix.__version__)
        self.assertRegex(nmfix.__version__, r"^\d+\.\d+\.\d+$")

    def test_list(self):
        code, out, _ = self.run_cli("--list")
        self.assertEqual(code, 0)
        for fix in FIXES:
            self.assertIn(fix.name, out)


class TestSwitches(Disks):
    def test_fix_switched_off(self):
        off = BY_NAME["asano-prices"]
        code, out, err = self.run_cli(*self.all_paths(), "--off", "asano-prices,zion-topic")
        self.assertEqual(code, 0, err)
        fixed3 = self.paths[3][:-4] + "-fixed.g64"
        for place in off.places:
            self.assertEqual(self.bytes_at(fixed3, place), original(place))
        for place in BY_NAME["zion-topic"].places:
            self.assertEqual(self.bytes_at(self.paths[2][:-4] + "-fixed.g64", place), original(place))
        for place in BY_NAME["hosaka-paycheck-message"].places:
            self.assertEqual(self.bytes_at(fixed3, place), place.new)
        self.assertIn("Switched off: asano-prices, zion-topic", out)
        self.assertNotIn("asano-prices (bug", out)

    def test_every_fix_off_one_at_a_time(self):
        for fix in FIXES:
            with self.subTest(fix=fix.name):
                target = os.path.join(self.dir, "off-" + fix.name)
                code, _, err = self.run_cli(*self.all_paths(), "--off", fix.name, "--out", target)
                self.assertEqual(code, 0, err)
                for place in fix.places:
                    if not place.alone:
                        path = os.path.join(target, f"side{place.side}.g64")
                        self.assertEqual(self.bytes_at(path, place), original(place))

    def test_unknown_fix_name(self):
        code, _, err = self.run_cli(*self.all_paths(), "--off", "no-such-fix")
        self.assertEqual(code, 2)
        self.assertIn("no fix is called no-such-fix", err)
        self.assertEqual(self.outputs(), [])


class TestRefusals(Disks):
    def assert_nothing_written(self, code, err):
        self.assertEqual(code, 1)
        self.assertIn("Nothing was written.", err)
        self.assertEqual(self.outputs(), [])
        self.assert_inputs_unchanged()

    def test_wrong_disk(self):
        other = self.put("other.g64", DiskMaker(title="something else").image())
        code, _, err = self.run_cli(self.paths[1], other)
        self.assert_nothing_written(code, err)
        self.assertIn("not one of the four disk images this program knows", err)
        self.assertIn("it is none of the four sides", err)
        self.assertIn("another release of the game", err)
        self.assertIn("cannot fix it", err)
        self.assertNotIn("--insist", err)

    def test_wrong_disk_insisted(self):
        other = self.put("other.g64", DiskMaker(title="something else").image())
        code, _, err = self.run_cli(other, "--insist")
        self.assert_nothing_written(code, err)
        self.assertIn("it is none of the four sides", err)
        self.assertIn("another release of the game", err)

    def test_other_dump_is_told_to_insist(self):
        """The same bytes at every place, in a file with another sha256: another dump, or the user's own saved games."""
        own = self.put("mine.g64", made_up_side(2, 99))
        code, _, err = self.run_cli(own)
        self.assert_nothing_written(code, err)
        self.assertIn("not one of the four disk images this program knows", err)
        self.assertIn("it is side 2 of the game, not yet fixed", err)
        self.assertIn("another dump of the same disk", err)
        self.assertIn("Add --insist", err)

    def test_fixed_disk_is_called_fixed(self):
        code, _, err = self.run_cli(*self.all_paths(), "--out", os.path.join(self.dir, "fixed"))
        self.assertEqual(code, 0, err)
        fixed = os.path.join(self.dir, "fixed", "side3.g64")
        code, _, err = self.run_cli(fixed, "--out", os.path.join(self.dir, "again"))
        self.assertEqual(code, 1)
        self.assertIn("Nothing was written.", err)
        self.assertIn("it is side 3 with every chosen fix in it already", err)
        self.assertIn("a copy that is fixed already", err)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "again")))

    def test_disk_fixed_in_part_is_told_to_insist(self):
        target = os.path.join(self.dir, "part")
        code, _, err = self.run_cli(*self.all_paths(), "--out", target, "--off", "asano-prices")
        self.assertEqual(code, 0, err)
        code, _, err = self.run_cli(os.path.join(target, "side3.g64"), "--out", os.path.join(self.dir, "again"))
        self.assertEqual(code, 1)
        self.assertIn("it is side 3 with some of the chosen fixes in it already", err)
        self.assertIn("Add --insist", err)

    def test_disk_that_fits_in_part_is_not_told_to_insist(self):
        place = BY_NAME["deck-number"].places[1]
        own = self.put("own3.g64", made_up_side(3, 3, lambda p: b"\x00\x00\x00" if p == place else None))
        code, _, err = self.run_cli(own)
        self.assert_nothing_written(code, err)
        self.assertIn("it looks like side 3, but 1 of the", err)
        self.assertIn("another release of the game", err)
        self.assertIn("--insist says which", err)

    def test_d64_is_named(self):
        for size in (174848, 175531, 196608, 197376):
            with self.subTest(size=size):
                image = self.put("side1.d64", bytes(size))
                for arguments in ((image,), (image, "--insist")):
                    code, _, err = self.run_cli(*arguments)
                    self.assert_nothing_written(code, err)
                    self.assertIn("by its size this is a D64 image", err)
                    self.assertIn("reads only G64 images", err)

    def test_not_a_g64(self):
        junk = self.put("junk.g64", b"not a disk image at all")
        code, _, err = self.run_cli(junk, "--insist")
        self.assert_nothing_written(code, err)
        self.assertIn("not a G64 image", err)

    def test_byte_that_does_not_match(self):
        place = BY_NAME["larry-moe-reply"].places[0]
        image = made_up_side(2, 2, lambda p: b"\x99" if p == place else None)
        path = self.put("side2.g64", image)            # its new hash is entered as the known side 2
        patcher.KNOWN_DISKS[2] = sha256(path)
        self.before[2] = sha256(path)
        code, _, err = self.run_cli(*self.all_paths())
        self.assert_nothing_written(code, err)
        self.assertIn("larry-moe-reply", err)
        self.assertIn("holds 99 where 24 was expected", err)
        self.assertIn("--off larry-moe-reply", err)
        # With that fix off, the rest goes through.
        code, _, err = self.run_cli(*self.all_paths(), "--off", "larry-moe-reply")
        self.assertEqual(code, 0, err)

    def test_byte_that_does_not_match_insisted(self):
        place = BY_NAME["deck-number"].places[1]
        path = self.put("own3.g64", made_up_side(3, 3, lambda p: b"\x00\x00\x00" if p == place else None))
        code, _, err = self.run_cli(path, "--insist")
        self.assert_nothing_written(code, err)

    def test_damaged_sector_at_a_place(self):
        place = BY_NAME["hosaka-paycheck-message"].places[0]
        maker_image = made_up_side(3, 3)
        disk = g64.Disk(maker_image)
        # Rebuild side 3 with a bad checksum in the sector of the place.
        maker = DiskMaker(title="made-up side 3", directory=False)
        for track in range(1, 36):
            for sector in range(g64.usual_sectors(track)):
                maker.put(track, sector, disk.read_sector(track, sector))
        maker.bad_checksum(place.track, place.sector)
        path = self.put("side3.g64", maker.image())
        patcher.KNOWN_DISKS[3] = sha256(path)
        self.before[3] = sha256(path)
        code, _, err = self.run_cli(path)
        self.assert_nothing_written(code, err)
        self.assertIn("cannot be read safely", err)

    def test_output_exists(self):
        existing = self.put("side1-fixed.g64", b"keep me")
        code, _, err = self.run_cli(*self.all_paths())
        self.assertEqual(code, 1)
        self.assertIn("exists already", err)
        with open(existing, "rb") as f:
            self.assertEqual(f.read(), b"keep me")
        self.assertEqual(self.outputs(), [existing])
        self.assert_inputs_unchanged()
        code, _, err = self.run_cli(*self.all_paths(), "--overwrite")
        self.assertEqual(code, 0, err)
        g64.Disk.open(existing)                        # now a fixed disk

    def originals_kept_apart(self, sides=(1, 2)):
        """Copies of some sides in work/ and the same files again in backup/, under the same names."""
        work, backup = os.path.join(self.dir, "work"), os.path.join(self.dir, "backup")
        os.mkdir(work)
        os.mkdir(backup)
        inputs = []
        for side in sides:
            with open(self.paths[side], "rb") as f:
                image = f.read()
            for folder in (work, backup):
                with open(os.path.join(folder, f"side{side}.g64"), "wb") as f:
                    f.write(image)
            inputs.append(os.path.join(work, f"side{side}.g64"))
        return inputs, backup

    def test_overwrite_never_replaces_an_original_that_is_not_an_input(self):
        """Originals kept in the --out folder under the same names are not inputs. --overwrite leaves them alone."""
        inputs, backup = self.originals_kept_apart()
        for switches in ((), ("--insist",)):
            with self.subTest(switches=switches):
                code, _, err = self.run_cli(*inputs, "--out", backup, "--overwrite", *switches)
                self.assertEqual(code, 1)
                self.assertIn("Nothing was written.", err)
                self.assertIn("is one of the four original disk images (side 1, by its sha256)", err)
                self.assertIn("never replaced", err)
                for side in (1, 2):
                    self.assertEqual(sha256(os.path.join(backup, f"side{side}.g64")), self.before[side])
                    self.assertEqual(sha256(os.path.join(self.dir, "work", f"side{side}.g64")), self.before[side])
                self.assertEqual(sorted(os.listdir(backup)), ["side1.g64", "side2.g64"])
        self.assert_inputs_unchanged()

    def test_one_original_in_the_way_stops_every_copy(self):
        """An old fixed copy may be replaced, but not when another output of the same run is an original."""
        inputs, backup = self.originals_kept_apart()
        old_copy = os.path.join(backup, "side1.g64")
        with open(old_copy, "wb") as f:
            f.write(b"an old fixed copy")
        code, _, err = self.run_cli(*inputs, "--out", backup, "--overwrite")
        self.assertEqual(code, 1)
        self.assertIn("Nothing was written.", err)
        self.assertIn("is one of the four original disk images (side 2, by its sha256)", err)
        with open(old_copy, "rb") as f:
            self.assertEqual(f.read(), b"an old fixed copy")
        self.assertEqual(sha256(os.path.join(backup, "side2.g64")), self.before[2])

    def test_writing_itself_never_replaces_an_original(self):
        """A second guard: an original that comes to stand at the output name after the check is not replaced."""
        inputs, backup = self.originals_kept_apart()
        target = os.path.join(self.dir, "fixed")
        plans = patcher.plan(inputs, patcher.chosen_fixes(), target, overwrite=True)
        plans[0].out = os.path.join(backup, "side1.g64")
        with self.assertRaises(patcher.Refused) as refused:
            patcher.write(plans[0], overwrite=True)
        self.assertIn("never replaced", str(refused.exception))
        self.assertEqual(sha256(plans[0].out), self.before[1])

    def test_never_writes_over_an_input(self):
        code, _, err = self.run_cli(*self.all_paths(), "--out", self.dir, "--overwrite")
        self.assertEqual(code, 1)
        self.assertIn("over an input", err)
        self.assert_inputs_unchanged()

    def test_never_writes_over_an_input_through_a_link(self):
        target = os.path.join(self.dir, "links")
        os.mkdir(target)
        os.symlink(self.paths[2], os.path.join(target, "side2.g64"))
        code, _, err = self.run_cli(self.paths[2], "--out", target, "--overwrite")
        self.assertEqual(code, 1)
        self.assertIn("over an input", err)
        self.assert_inputs_unchanged()

    def test_never_writes_over_an_input_given_later(self):
        """The fixed copy of the first disk has the name of the second input."""
        with open(self.paths[1], "rb") as f:
            first = self.put("x.g64", f.read())
        with open(self.paths[2], "rb") as f:
            second = self.put("x-fixed.g64", f.read())
        before = sha256(first), sha256(second)
        for order in ((first, second), (second, first)):
            with self.subTest(order=[os.path.basename(p) for p in order]):
                code, _, err = self.run_cli(*order, "--overwrite")
                self.assertEqual(code, 1)
                self.assertIn("over an input", err)
                self.assertIn("Nothing was written.", err)
                self.assertEqual((sha256(first), sha256(second)), before)
                self.assertEqual(sorted(os.listdir(self.dir)),
                                 sorted(["x.g64", "x-fixed.g64"] + [f"side{s}.g64" for s in (1, 2, 3, 4)]))

    def test_never_writes_over_an_input_given_later_under_another_name(self):
        """The fixed copy of the first disk would replace a second name of an input that comes later."""
        with open(self.paths[1], "rb") as f:
            first = self.put("x.g64", f.read())
        os.link(self.paths[2], os.path.join(self.dir, "x-fixed.g64"))
        code, _, err = self.run_cli(first, self.paths[2], "--overwrite")
        self.assertEqual(code, 1)
        self.assertIn("over an input", err)
        self.assert_inputs_unchanged()
        self.assertEqual(sha256(os.path.join(self.dir, "x-fixed.g64")), self.before[2])

    def test_writing_itself_refuses_every_input(self):
        """A second guard: even a plan that names an input as its output does not get it written."""
        plans = patcher.plan([self.paths[1], self.paths[2]], patcher.chosen_fixes())
        plans[0].out = self.paths[2]
        patcher.KNOWN_DISKS[2] = "0" * 64       # an input that is not an original: only this guard is left to stop it
        with self.assertRaises(g64.G64Error):
            patcher.write(plans[0], overwrite=True)
        self.assert_inputs_unchanged()

    def test_same_side_twice(self):
        with open(self.paths[2], "rb") as f:
            copy = self.put("copy.g64", f.read())
        code, _, err = self.run_cli(self.paths[2], copy)
        self.assert_nothing_written(code, err)
        self.assertIn("side 2 was given already", err)

    def test_same_file_twice(self):
        code, _, err = self.run_cli(self.paths[2], self.paths[2])
        self.assert_nothing_written(code, err)
        self.assertIn("given twice", err)

    def test_two_inputs_whose_copies_would_have_one_name(self):
        """In a folder given with --out, and beside the inputs when the names differ only by a missing ending."""
        other = os.path.join(self.dir, "other")
        os.mkdir(other)
        with open(self.paths[2], "rb") as source, open(os.path.join(other, "side1.g64"), "wb") as f:
            f.write(source.read())
        code, _, err = self.run_cli(self.paths[1], os.path.join(other, "side1.g64"), "--out",
                                    os.path.join(self.dir, "fixed"))
        self.assert_nothing_written(code, err)
        self.assertIn(f"the fixed copies of {self.paths[1]} and {os.path.join(other, 'side1.g64')} would have the "
                      f"same name, {os.path.join(self.dir, 'fixed', 'side1.g64')}", err)
        self.assertIn("leave --out away", err)
        with open(self.paths[3], "rb") as source:
            bare = self.put("side4", source.read())
        code, _, err = self.run_cli(self.paths[4], bare)
        self.assert_nothing_written(code, err)
        self.assertIn(f"would have the same name, {os.path.join(self.dir, 'side4-fixed.g64')}", err)
        self.assertIn("names that differ by more than their ending", err)
        self.assertNotIn("--out", err)

    def test_a_folder_given_as_a_disk(self):
        code, _, err = self.run_cli(self.dir)
        self.assert_nothing_written(code, err)
        self.assertIn("this is a folder", err)

    def test_missing_file(self):
        code, _, err = self.run_cli(os.path.join(self.dir, "none.g64"))
        self.assert_nothing_written(code, err)

    def test_more_than_four_points_at_the_fixed_copies(self):
        """A pattern such as side*.g64 also matches the fixed copies of an earlier run."""
        code, _, err = self.run_cli(*self.all_paths())
        self.assertEqual(code, 0, err)
        code, _, err = self.run_cli(*self.all_paths(), *self.outputs(), "--out", os.path.join(self.dir, "fixed"))
        self.assertEqual(code, 2)
        self.assertIn("8 were given", err)
        self.assertIn("4 of them have names that end in -fixed", err)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "fixed")))

    def test_one_bad_disk_stops_all(self):
        other = self.put("other.g64", DiskMaker(title="something else").image())
        code, _, err = self.run_cli(*self.all_paths(), other)
        self.assertEqual(code, 2)                      # five disks
        code, _, err = self.run_cli(self.paths[1], self.paths[2], other)
        self.assert_nothing_written(code, err)


class TestStoppedWhileWriting(Disks):
    """A run that fails while it writes says which copies it wrote and which it did not."""

    def failing_at(self, number, error):
        """cli.write that raises `error` at its `number`th call and writes as usual before that."""
        calls = []

        def write(plan_, overwrite=False):
            calls.append(plan_.out)
            if len(calls) == number:
                raise error
            return patcher.write(plan_, overwrite)

        patch = mock.patch.object(cli, "write", write)
        patch.start()
        self.addCleanup(patch.stop)

    def test_says_which_copies_were_written_and_which_not(self):
        target = os.path.join(self.dir, "fixed")
        self.failing_at(3, OSError(27, "File too large"))
        code, out, err = self.run_cli(*self.all_paths(), "--out", target)
        self.assertEqual(code, 1)
        names = [os.path.join(target, f"side{side}.g64") for side in (1, 2, 3, 4)]
        self.assertIn(f"error: {names[2]}: [Errno 27] File too large", err)
        self.assertIn("2 of the 4 fixed copies were written and are complete", err)
        written, rest = err.split("Not written:")
        for name in names[:2]:
            self.assertIn(name, written.split("are complete")[1])
            self.assertIn(f"wrote {name}", out)
            g64.Disk.open(name)
        for name in names[2:]:
            self.assertIn(name, rest)
            self.assertNotIn(name, written.split("are complete")[1])
            self.assertFalse(os.path.exists(name))
        self.assertNotIn("Nothing was written.", err)
        self.assertEqual(sorted(os.listdir(target)), ["side1.g64", "side2.g64"])
        self.assert_inputs_unchanged()

    def test_says_so_when_nothing_was_written(self):
        target = os.path.join(self.dir, "new", "deep", "folder")
        full = mock.patch.object(g64, "save_new", side_effect=OSError(28, "No space left on device"))
        full.start()                    # fails after the folder for the copies has been made
        self.addCleanup(full.stop)
        code, out, err = self.run_cli(*self.all_paths(), "--out", target)
        self.assertEqual(code, 1)
        self.assertIn("[Errno 28] No space left on device", err)
        self.assertIn("Nothing was written.", err)
        self.assertNotIn("wrote", out)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "new")))    # the folders made for it are gone again
        self.assert_inputs_unchanged()

    def test_a_folder_that_was_there_stays(self):
        target = os.path.join(self.dir, "there")
        os.mkdir(target)
        full = mock.patch.object(g64, "save_new", side_effect=OSError(28, "No space left on device"))
        full.start()                    # fails after the folder for the copies has been made
        self.addCleanup(full.stop)
        code, _, err = self.run_cli(*self.all_paths(), "--out", os.path.join(target, "new"))
        self.assertEqual(code, 1)
        self.assertIn("Nothing was written.", err)
        self.assertEqual(os.listdir(target), [])

    def test_the_path_is_not_said_twice(self):
        self.failing_at(1, g64.G64Error(f"{self.paths[1][:-4]}-fixed.g64: already exists"))
        code, _, err = self.run_cli(self.paths[1])
        self.assertEqual(code, 1)
        self.assertEqual(err.count(f"{self.paths[1][:-4]}-fixed.g64"), 1)

    def test_a_copy_that_fails_its_check_is_removed(self):
        """If a new file does not hold what it should when it is read back, it does not stay."""
        with mock.patch.object(patcher, "check_written", side_effect=RuntimeError("the file is wrong")):
            code, _, err = self.run_cli(self.paths[1], self.paths[2])
        self.assertEqual(code, 1)
        self.assertIn("the file is wrong", err)
        self.assertIn("Nothing was written.", err)
        self.assertEqual(self.outputs(), [])
        self.assert_inputs_unchanged()


class TestOwnDisks(Disks):
    """Disks that are not the originals, written with --insist."""

    def test_own_disk_is_recognised_by_its_bytes(self):
        own = self.put("mine.g64", made_up_side(2, 99))
        code, out, err = self.run_cli(own, "--insist")
        self.assertEqual(code, 0, err)
        self.assertIn("side 2, not an original disk", out)

    def test_saved_game_with_the_exit_is_fixed(self):
        slot = BY_NAME["street48-exit"].places[2]
        own = self.put("mine1.g64", made_up_side(1, 98, lambda p: original(p) if p == slot else None))
        code, out, err = self.run_cli(own, "--insist")
        self.assertEqual(code, 0, err)
        self.assertIn("saved game 2: 1 byte changed", out)
        self.assertEqual(self.bytes_at(own[:-4] + "-fixed.g64", slot), slot.new)

    def test_saved_game_with_other_bytes(self):
        slot = BY_NAME["street48-exit"].places[3]
        own = self.put("mine1.g64", made_up_side(1, 97, lambda p: b"\x00\x00\x00\x00" if p == slot else None))
        code, _, err = self.run_cli(own, "--insist")
        self.assertEqual(code, 1)
        self.assertIn("saved game 3", err)

    def test_fixed_disk_again(self):
        code, _, err = self.run_cli(*self.all_paths())
        self.assertEqual(code, 0, err)
        fixed = self.paths[1][:-4] + "-fixed.g64"
        code, out, err = self.run_cli(fixed, "--insist", "--out", os.path.join(self.dir, "again"))
        self.assertEqual(code, 0, err)
        self.assertIn("0 bytes changed", out)
        self.assertNotIn("1 byte changed", out)

    def test_fix_found_in_part(self):
        fix = BY_NAME["ice-breaking"]
        own = self.put("mine1.g64", made_up_side(1, 96, lambda p: p.new if p == fix.places[1] else None))
        code, _, err = self.run_cli(own, "--insist")
        self.assertEqual(code, 1)
        self.assertIn("in part only", err)


class TestBytesAround(Disks):
    """A place that checks a single original byte also checks the bytes around it, by their sha256."""

    def short(self):
        fix = BY_NAME["larry-moe-reply"]
        return fix, fix.places[0]

    def test_other_bytes_around_a_place_refuse_it(self):
        """For a place of one byte and for places of two bytes, also where the run is shorter on one side."""
        cases = ((BY_NAME["larry-moe-reply"], 0, "before"), (BY_NAME["larry-moe-reply"], 0, "after"),
                 (BY_NAME["music-menu-exit"], 0, "before"), (BY_NAME["music-menu-exit"], 0, "after"),
                 (BY_NAME["hardware-repair-level"], 2, "before"), (BY_NAME["hardware-repair-level"], 2, "after"),
                 (BY_NAME["asano-prices"], 0, "before"), (BY_NAME["asano-prices"], 1, "after"))
        for number, (fix, index, where) in enumerate(cases):
            place = fix.places[index]
            with self.subTest(fix=fix.name, place=index, where=where):
                own = self.put(f"mine{number}.g64",
                               made_up_side(place.side, 95, spoil=lambda p: where if p == place else None))
                self.assertEqual(self.bytes_at(own, place), place.old)      # the bytes themselves are as expected
                code, _, err = self.run_cli(own, "--insist")
                self.assertEqual(code, 1)
                self.assertIn("Nothing was written.", err)
                self.assertIn(f"fix {fix.name}", err)
                self.assertIn(f"but the {place.before + place.size + place.after} bytes there, from "
                              f"{place.before} before it to {place.after} after it, are not the original's", err)
                self.assertIn(f"--off {fix.name}", err)
                self.assertFalse(os.path.exists(own[:-4] + "-fixed.g64"))
                code, out, err = self.run_cli(own, "--insist", "--off", fix.name)
                self.assertEqual(code, 0, err)
                self.assertEqual(self.bytes_at(own[:-4] + "-fixed.g64", place), place.old)

    def test_other_bytes_around_a_place_without_insisting(self):
        fix, place = self.short()
        own = self.put("mine.g64", made_up_side(2, 95, spoil=lambda p: "after" if p == place else None))
        code, _, err = self.run_cli(own)
        self.assertEqual(code, 1)
        self.assertIn("it looks like side 2, but 1 of the", err)

    def test_a_fixed_place_still_has_its_surroundings_checked(self):
        """With the new byte at the place, the bytes around it must still be the original's."""
        fix, place = self.short()
        good = self.put("good.g64", made_up_side(2, 94, change=lambda p: p.new if p == place else None))
        code, out, err = self.run_cli(good, "--insist")
        self.assertEqual(code, 0, err)
        self.assertIn(f"{place.where}: already as fixed, left alone", out)
        bad = self.put("bad.g64", made_up_side(2, 94, change=lambda p: p.new if p == place else None,
                                               spoil=lambda p: "before" if p == place else None))
        code, _, err = self.run_cli(bad, "--insist")
        self.assertEqual(code, 1)
        self.assertIn("are not the original's", err)

    def test_every_short_place_is_checked_with_its_surroundings(self):
        """The real table: no place rests on one or two bytes alone, and no run reaches into another place or out of
        the sector. A run has 16 bytes on either side, or as many as there are before the next place."""
        places = [(fix.name, p) for fix in REAL_FIXES for p in fix.places]
        short = {1: 0, 2: 0}
        for name, p in places:
            if p.old is not None and len(p.old) <= 2:
                short[len(p.old)] += 1
                self.assertRegex(p.around_sha256 or "", "^[0-9a-f]{64}$", name)
            if p.around_sha256:
                self.assertLessEqual(len(p.old), 2, name)
                first, last = p.position - p.before, p.position + p.size + p.after
                self.assertTrue(0 <= first and last <= 256, name)
                nearest = {"before": 16, "after": 16}
                for other_name, q in places:
                    if q is not p and (q.side, q.track, q.sector) == (p.side, p.track, p.sector):
                        self.assertTrue(q.position + q.size <= first or last <= q.position, f"{name}, {other_name}")
                        if q.position < p.position:
                            nearest["before"] = min(nearest["before"], p.position - q.position - q.size)
                        else:
                            nearest["after"] = min(nearest["after"], q.position - p.position - p.size)
                self.assertEqual((p.before, p.after), (nearest["before"], nearest["after"]), name)
                self.assertGreaterEqual(p.before + p.after, 26, name)
        self.assertEqual(short, {1: 9, 2: 8})


class TestHashedPlaces(Disks):
    """Places whose original bytes are known only by their sha256."""

    def hashed(self):
        for fix in FIXES:
            for place in fix.places:
                if place.old is None:
                    return fix, place
        self.skipTest("no place is kept as a sha256")

    def test_hashed_place_that_does_not_match(self):
        fix, place = self.hashed()
        image = made_up_side(place.side, place.side, lambda p: bytes(p.size) if p == place else None)
        path = self.put(f"side{place.side}.g64", image)
        patcher.KNOWN_DISKS[place.side] = sha256(path)
        self.before[place.side] = sha256(path)
        code, _, err = self.run_cli(*self.all_paths())
        self.assertEqual(code, 1)
        self.assertIn(fix.name, err)
        self.assertIn(f"the original {place.size} bytes (sha256 {place.old_sha256})", err)
        self.assertEqual(self.outputs(), [])
        code, _, err = self.run_cli(*self.all_paths(), "--off", fix.name)
        self.assertEqual(code, 0, err)

    def test_counts_only_the_bytes_that_differ(self):
        fix, place = self.hashed()
        code, out, err = self.run_cli(self.paths[place.side], "--check")
        self.assertEqual(code, 0, err)
        n = sum(a != b for a, b in zip(original(place), place.new))
        self.assertIn(f"{place.where}: {n} byte{'s' if n > 1 else ''} changed", out)


# The fixed copies that the four known disks give with every fix on: side number, sha256 of the file.
FIXED_DISKS = {
    1: "ba9bb3505f08ae2a84f75d6705f7498190fe37fa502863e28a79808398fd8ec1",
    2: "f84d4052ac33aa95aa1645dd9db8bd44159737f926741b58b112dffd3b2d1765",
    3: "2d5935072058c6e0c1a961a7fe1a7e7ff99a3e0a32d90854d41c30e4ddaaa626",
    4: "04d581c5978f1ce3e2446e4c2a5c566a791f07bae25068ccd9bbdcb2f8834935",
}
BYTES_CHANGED = {1: 78, 2: 95, 3: 23, 4: 17}        # in the sectors of each side, with every fix on
ORIGINALS = os.environ.get("NMFIX_ORIGINAL_DISKS")


@unittest.skipUnless(ORIGINALS, "set NMFIX_ORIGINAL_DISKS to a folder that holds the four original G64 images")
class TestOriginalDisks(unittest.TestCase):
    """The real table of fixes on the real disks. Runs only when NMFIX_ORIGINAL_DISKS names a folder that holds the
    four original images, under any names. They are only read: the tests work on copies in a scratch folder, which
    is removed afterwards, and check at the end that the files in that folder are as they were."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.dir = folder.name
        by_hash = {digest: side for side, digest in KNOWN_DISKS.items()}
        cls.originals, cls.paths = {}, {}
        for name in sorted(os.listdir(ORIGINALS)):
            path = os.path.join(ORIGINALS, name)
            if name.lower().endswith(".g64") and os.path.isfile(path):
                side = by_hash.get(sha256(path))
                if side and side not in cls.originals:
                    cls.originals[side] = path
                    cls.paths[side] = os.path.join(cls.dir, f"side{side}.g64")
                    with open(path, "rb") as source, open(cls.paths[side], "wb") as copy:
                        copy.write(source.read())
        if sorted(cls.originals) != [1, 2, 3, 4]:
            raise AssertionError(f"NMFIX_ORIGINAL_DISKS: sides {sorted(cls.originals)} found in that folder, by sha256; "
                                 f"all four are needed")
        cls.addClassCleanup(cls.originals_are_as_they_were)

    @classmethod
    def originals_are_as_they_were(cls):
        for side, path in cls.originals.items():
            assert sha256(path) == KNOWN_DISKS[side], f"{path} has changed"

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main([str(a) for a in args], out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def all_paths(self):
        return [self.paths[side] for side in (1, 2, 3, 4)]

    def fixed(self, name, *switches):
        """Fixed copies of all four sides in a new folder: {side: path}."""
        target = os.path.join(self.dir, name)
        code, out, err = self.run_cli(*self.all_paths(), "--out", target, *switches)
        self.assertEqual(code, 0, err)
        return {side: os.path.join(target, f"side{side}.g64") for side in (1, 2, 3, 4)}, out

    def sector(self, path, place):
        return g64.Disk.open(path).read_sector(place.track, place.sector)

    def test_fixed_copies_are_the_known_ones(self):
        copies, out = self.fixed("all")
        for side, path in copies.items():
            self.assertEqual(sha256(path), FIXED_DISKS[side], f"side {side}")
            self.assertIn(f"wrote {path}: {BYTES_CHANGED[side]} bytes changed", out)
        for side, path in self.paths.items():
            self.assertEqual(sha256(path), KNOWN_DISKS[side])
        self.assertNotIn("not an original disk", out)

    def test_only_the_bytes_of_the_fixes_change(self):
        copies, _ = self.fixed("diff")
        for side in (1, 2, 3, 4):
            before, after = g64.Disk.open(self.paths[side]), g64.Disk.open(copies[side])
            expected = set()
            for fix in REAL_FIXES:
                for p in fix.places:
                    if p.side == side and not p.alone:
                        old = before.read_sector(p.track, p.sector)[p.position:p.position + p.size]
                        self.assertTrue(p.is_original(old), fix.name)
                        expected |= {(p.track, p.sector, p.position + i) for i in range(p.size) if old[i] != p.new[i]}
            found = set()
            for track in range(1, 36):
                for sector in range(g64.usual_sectors(track)):
                    a, b = before.read_sector(track, sector), after.read_sector(track, sector)
                    found |= {(track, sector, i) for i in range(256) if a[i] != b[i]}
            self.assertEqual(found, expected, f"side {side}")
            self.assertEqual(len(found), BYTES_CHANGED[side])
            self.assertEqual(len(before.image), len(after.image))

    def test_every_fix_off_alone(self):
        for fix in REAL_FIXES:
            with self.subTest(fix=fix.name):
                copies, _ = self.fixed("off-" + fix.name, "--off", fix.name)
                for p in fix.places:
                    sector = self.sector(copies[p.side], p)
                    if not p.alone:
                        self.assertTrue(p.is_original(sector[p.position:p.position + p.size]))
                    self.assertTrue(p.surroundings_are_original(sector))

    def test_all_fixes_off_gives_the_same_files(self):
        copies, _ = self.fixed("none", "--off", ",".join(fix.name for fix in REAL_FIXES))
        for side, path in copies.items():
            self.assertEqual(sha256(path), KNOWN_DISKS[side])

    def test_fixed_copies_fixed_again(self):
        copies, _ = self.fixed("once")
        target = os.path.join(self.dir, "twice")
        code, out, err = self.run_cli(*copies.values(), "--insist", "--out", target)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count("0 bytes changed"), 4)
        for side in (1, 2, 3, 4):
            self.assertEqual(sha256(os.path.join(target, f"side{side}.g64")), FIXED_DISKS[side])
        code, _, err = self.run_cli(*copies.values(), "--out", os.path.join(self.dir, "refused"))
        self.assertEqual(code, 1)
        self.assertIn("a copy that is fixed already", err)

    def test_the_shipped_saved_games_lack_the_exit(self):
        code, out, err = self.run_cli(self.paths[1], "--check")
        self.assertEqual(code, 0, err)
        for number in (1, 2, 3, 4):
            self.assertIn(f"saved game {number}: already as fixed, left alone", out)


class TestReadme(unittest.TestCase):
    """What the README says about the table and the disks is what the table and the tests hold."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(REPOSITORY, "README.md"), encoding="utf-8") as f:
            cls.text = f.read()

    def test_names_every_fix_with_its_bug_and_its_sides(self):
        for fix in REAL_FIXES:
            sides = ", ".join(str(side) for side in sorted({p.side for p in fix.places}))
            row = [line for line in self.text.splitlines() if line.startswith(f"| `{fix.name}` | {fix.bug} |")]
            self.assertEqual(len(row), 1, fix.name)
            self.assertRegex(row[0], rf"\| {sides} \| (certain|fault certain|a reading) \|$", fix.name)

    def test_gives_the_sha256_of_the_original_and_the_fixed_disks(self):
        for side in (1, 2, 3, 4):
            self.assertIn(f"| {side} | `{KNOWN_DISKS[side]}` |", self.text)
            self.assertIn(f"| {side} | `{FIXED_DISKS[side]}` |", self.text)

    def test_counts_what_it_holds_of_the_game(self):
        places = [p for fix in REAL_FIXES for p in fix.places]
        kept = [p for p in places if p.old is not None]
        hashed = [p for p in places if p.old is None]

        def once(some, what):
            """The bytes of these places with each change of a fix counted once, however many copies of the code it
            is made to. The same bytes in two fixes are two changes."""
            return {(fix.name, getattr(p, what)) for fix in REAL_FIXES for p in fix.places if p in some}

        around = [p for p in places if p.around_sha256]
        for sentence in (
                f"**Original bytes, kept as checks: {sum(len(p.old) for p in kept)}.** At {len(kept)} of the "
                f"{len(places)} places",
                f"{min(len(p.old) for p in kept)} to {max(len(p.old) for p in kept)} at a place",
                f"counted once, it is {sum(len(old) for _, old in once(kept, 'old'))} bytes",
                f"**At the other {len(hashed)} places, only a sha256.** These are longer runs, "
                f"{min(p.size for p in hashed)} to {max(p.size for p in hashed)} bytes",
                f"each of the {len(around)} places that check only one or two bytes: 16 on either side, or 10 where",
                f"**New bytes: {sum(len(p.new) for p in places)}**, or "
                f"{sum(len(new) for _, new in once(places, 'new'))} if",
                f"On the disks, {sum(BYTES_CHANGED.values())} bytes change, out of the {4 * 683 * 256:,} bytes",
                f"({BYTES_CHANGED[1]}, {BYTES_CHANGED[2]}, {BYTES_CHANGED[3]} and {BYTES_CHANGED[4]} on sides 1 to 4)"):
            self.assertIn(sentence, " ".join(self.text.split()), sentence)
        self.assertEqual({(p.before, p.after) for p in around}, {(16, 16), (16, 10), (10, 16)})
        self.assertEqual(sorted({len(p.old) for p in around}), [1, 2])

    def test_names_nothing_a_reader_cannot_look_up(self):
        """No commit of another repository, and no file that is not here."""
        self.assertIsNone(re.search(r"\b[0-9a-f]{40}\b", self.text))
        for name in re.findall(r"\]\(([^)#]+)\)", self.text):
            self.assertTrue(os.path.exists(os.path.join(REPOSITORY, name)), name)


class TestBugList(unittest.TestCase):
    """BUGS.md has an entry for every fix, under the number the program prints, and the README agrees with it."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(REPOSITORY, "BUGS.md"), encoding="utf-8") as f:
            text = f.read()
        cls.head, rest = text.split("\n## Fixed\n")
        cls.fixed, rest = rest.split("\n## Not fixed\n")
        cls.not_fixed, cls.not_bugs = rest.split("\n## Not bugs\n")
        with open(os.path.join(REPOSITORY, "README.md"), encoding="utf-8") as f:
            cls.readme = f.read()

    @staticmethod
    def entries(part):
        """{number: text of the entry} of a part whose entries begin with '### N. '."""
        pieces = re.split(r"^### (\d+)\. ", part, flags=re.M)
        return {int(number): text for number, text in zip(pieces[1::2], pieces[2::2])}

    def test_every_fix_has_its_entry(self):
        entries = self.entries(self.fixed)
        self.assertEqual(sorted(entries), sorted(fix.bug for fix in REAL_FIXES))
        for fix in REAL_FIXES:
            entry = " ".join(entries[fix.bug].split())
            self.assertIn(f"`{fix.name}`", entry, fix.bug)
            for heading in ("**What the player sees.**", "**Cause.**", "**The fix.**", "**How sure.**",
                            "*How it is known:*"):
                self.assertIn(heading, entry, f"{fix.bug}: {heading}")
            for side in {p.side for p in fix.places}:
                self.assertRegex(entry, rf"\b[Ss]ide {side}\b|sides [^.]*\b{side}\b", f"{fix.bug}: side {side}")
            self.assertRegex(self.head, rf"(?m)^\| {fix.bug} \| .* \| `{fix.name}` \|$")

    def test_the_bugs_left_are_those_of_the_readme(self):
        entries = self.entries(self.not_fixed)
        self.assertEqual(len(entries), 8)
        for number, entry in entries.items():
            self.assertIn("**Why it is left.**", entry, number)
            self.assertRegex(self.head, rf"(?m)^\| {number} \| .* \| not fixed \|$")
        table = self.readme.split("\n## Not fixed\n")[1].split("\n## ")[0]
        self.assertEqual(sorted(int(n) for n in re.findall(r"(?m)^\| (\d+) \|", table)), sorted(entries))

    def test_every_number_from_1_to_35_is_there_once(self):
        numbers = list(self.entries(self.fixed)) + list(self.entries(self.not_fixed))
        for item in re.findall(r"(?m)^- \*\*([\d, ]+)\.", self.not_bugs):
            numbers += [int(n) for n in item.split(",")]
        self.assertEqual(sorted(numbers), list(range(1, 36)))
        self.assertEqual(len(self.entries(self.fixed)) + len(self.entries(self.not_fixed)), 25)


class TestTable(unittest.TestCase):
    """The real table of fixes."""

    def test_few_original_bytes(self):
        """Rule of this program: it keeps at most a few original bytes of a place; longer runs only as a sha256."""
        for fix in REAL_FIXES:
            for p in fix.places:
                if p.old is None:
                    self.assertRegex(p.old_sha256, "^[0-9a-f]{64}$")
                else:
                    self.assertLessEqual(len(p.old), 9, fix.name)

    def test_known_disks(self):
        self.assertEqual(sorted(KNOWN_DISKS), [1, 2, 3, 4])

    def test_places_do_not_overlap(self):
        seen = {}
        for fix in REAL_FIXES:
            for p in fix.places:
                for i in range(p.size):
                    key = (p.side, p.track, p.sector, p.position + i)
                    self.assertNotIn(key, seen, f"{fix.name} and {seen.get(key)}")
                    seen[key] = fix.name

    def test_places_are_on_the_disk(self):
        for fix in REAL_FIXES:
            for p in fix.places:
                self.assertIn(p.side, KNOWN_DISKS)
                self.assertLess(p.sector, g64.usual_sectors(p.track))

    def test_images_are_ignored_in_small_and_capital_letters(self):
        """.gitignore keeps disk images, snapshots and unfinished copies out, however their endings are written."""
        import fnmatch
        with open(os.path.join(REPOSITORY, ".gitignore")) as f:
            patterns = [line.strip() for line in f if line.strip() and not line.startswith("#")]
        for name in ("side1.g64", "SIDE1.G64", "side1.G64", "game.d64", "GAME.D64", "dump.nib", "DUMP.NIB",
                     "Dump.Nib", "state.vsf", "STATE.VSF", "side1-fixed.g64.1234.part", "screen.png", "SCREEN.PNG",
                     "side1.p64", "SIDE1.P64", "memory.bin", "MEMORY.BIN", "disks.zip", "Disks.ZIP", "disks.7z",
                     "disks.tar", "disks.tar.gz", "disks.tgz"):
            self.assertTrue(any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns), name)
        for root, _, files in os.walk(REPOSITORY):
            if ".git" in root.split(os.sep) or "__pycache__" in root:
                continue
            for name in files:
                if name.endswith((".py", ".md")) or name in ("LICENSE", ".gitignore", ".gitattributes"):
                    self.assertFalse(any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns), name)

    def test_line_ends_are_fixed(self):
        """The sha256 of g64.py holds only if a checkout does not turn its line ends into CR LF."""
        with open(os.path.join(REPOSITORY, ".gitattributes")) as f:
            self.assertIn("* text=auto eol=lf", [line.strip() for line in f])
        for folder in ("nmfix", "tests", os.path.join("tests", "c64re")):
            for name in os.listdir(os.path.join(REPOSITORY, folder)):
                if name.endswith(".py"):
                    with open(os.path.join(REPOSITORY, folder, name), "rb") as f:
                        self.assertNotIn(b"\r", f.read(), name)

    COPIES = {      # the two files taken unchanged from the toolkit: where they say so, and their sha256
        os.path.join("nmfix", "g64.py"):
            (os.path.join("nmfix", "__init__.py"), "93a4cb5208297cd1be0400db6f64c96dc45415fec7df1a884ae3a2f1f13a9562"),
        os.path.join("tests", "c64re", "testdisk.py"):
            (os.path.join("tests", "c64re", "__init__.py"),
             "46d4bf8573261398b5fd3932b66d0c7f9cfb9a02fa17513c53c8161fbf476b5e"),
    }

    def test_the_copied_files_are_the_named_copies(self):
        """Each has the sha256 that the note about it gives."""
        for name, (note, digest) in self.COPIES.items():
            self.assertEqual(sha256(os.path.join(REPOSITORY, name)), digest, name)
            with open(os.path.join(REPOSITORY, note), encoding="utf-8") as f:
                text = " ".join(f.read().split())
            self.assertIn(digest, text, note)
            self.assertIn("unchanged copy", text, note)
            self.assertIn("not yet published", text, note)

    def test_no_file_names_a_commit(self):
        """No file of the program, the tests or the documents gives a commit of a repository that a reader cannot look
        up: nothing in them reads like a git hash."""
        paths = [os.path.join(REPOSITORY, name)
                 for name in ("README.md", "BUGS.md", "LICENSE", ".gitignore", ".gitattributes")]
        for folder in ("nmfix", "tests"):
            for root, _, files in os.walk(os.path.join(REPOSITORY, folder)):
                paths += [os.path.join(root, name) for name in files if name.endswith(".py")]
        self.assertGreater(len(paths), 12)
        new_bytes = {p.new.hex() for fix in REAL_FIXES for p in fix.places}    # one fix writes 20 bytes: 40 digits
        for path in paths:
            with open(path, encoding="utf-8") as f:
                found = set(re.findall(r"\b[0-9a-f]{40}\b", f.read()))
            self.assertEqual(found - new_bytes, set(), path)


if __name__ == "__main__":
    unittest.main()
