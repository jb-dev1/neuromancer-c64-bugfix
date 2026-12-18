"""Check the disks and write fixed copies. The input files are only read."""
import hashlib
import os
from dataclasses import dataclass, field

from . import g64
from .fixes import FIXES, KNOWN_DISKS


D64_SIZES = (174848, 175531, 196608, 197376)       # 35 or 40 tracks, without and with the list of sector errors


class Refused(Exception):
    """A disk that cannot be fixed. Nothing is written for it."""


@dataclass
class Change:
    fix: object
    place: object
    state: str          # "change": the original bytes are there; "done": the new bytes are already there
    found: bytes = b""  # what the disk held at the place

    @property
    def differing(self):
        """How many bytes the change alters."""
        return sum(a != b for a, b in zip(self.found, self.place.new)) if self.state == "change" else 0


@dataclass
class Plan:
    """What will happen to one input disk."""
    path: str
    side: int
    known: bool
    disk: object = None
    changes: list = field(default_factory=list)
    out: str = None
    inputs: list = field(default_factory=list)      # (real path, identity) of every input of this run
    exists: bool = False                            # whether a file stood at `out` when the plan was made

    @property
    def to_write(self):
        return [c for c in self.changes if c.state == "change"]


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def chosen_fixes(off=()):
    unknown = sorted(set(off) - {fix.name for fix in FIXES})
    if unknown:
        raise ValueError("no fix is called " + ", ".join(unknown) + "; --list shows the names")
    return [fix for fix in FIXES if fix.default and fix.name not in off]


def read_sector(disk, place):
    """The 256 bytes of the sector of a place, or a Refused that says why they cannot be read."""
    try:
        return disk.read_sector(place.track, place.sector)
    except g64.SectorError as error:
        raise Refused(f"track {place.track} sector {place.sector} cannot be read safely: {error}") from None


def read_place(disk, place):
    """The bytes at a place."""
    return read_sector(disk, place)[place.position:place.position + place.size]


def state_of(disk, place):
    """(state, the bytes found at the place). "change": the original bytes are there. "done": the new bytes are there
    already. "around": one of the two, but the bytes around the place are not the original's. None: other bytes."""
    sector = read_sector(disk, place)
    found = sector[place.position:place.position + place.size]
    if place.is_original(found):
        state = "change"
    elif found == place.new:
        state = "done"
    else:
        return None, found
    return (state if place.surroundings_are_original(sector) else "around"), found


def check_side(disk, side, fixes):
    """Every place of every chosen fix on this side, with its state. Raises Refused if any byte is not as expected."""
    changes = []
    for fix in fixes:
        places = [p for p in fix.places if p.side == side]
        states = []
        for place in places:
            state, found = state_of(disk, place)
            if state is None:
                raise Refused(f"fix {fix.name}: {place.where}: track {place.track} sector {place.sector} holds "
                              f"{found.hex(' ')} where {place.expected()} was expected. "
                              f"Switch the fix off with --off {fix.name} to fix the rest of this disk")
            if state == "around":
                raise Refused(f"fix {fix.name}: {place.where}: track {place.track} sector {place.sector} holds "
                              f"{found.hex(' ')} at the place, as expected, but the "
                              f"{place.before + place.size + place.after} bytes there, from {place.before} before it "
                              f"to {place.after} after it, are not the original's (by their sha256), so this is not "
                              f"what the fix was written for. "
                              f"Switch the fix off with --off {fix.name} to fix the rest of this disk")
            states.append(state)
            changes.append(Change(fix, place, state, found))
        together = {s for s, p in zip(states, places) if not p.alone}
        if len(together) > 1:
            raise Refused(f"fix {fix.name} is on this disk in part only: some places hold the original bytes and "
                          f"others the new ones. Switch the fix off with --off {fix.name} to fix the rest")
    return changes


def which_side(disk, fixes):
    """For a disk that is not known: the side most of whose places hold the original or the fixed bytes.

    More than half of that side's places must fit, and no other side may fit as well. check_side() then says exactly
    which byte, if any, is not as expected."""
    scores = {}
    for side in sorted(KNOWN_DISKS):
        places = [p for fix in fixes for p in fix.places if p.side == side]
        if not places:
            continue
        fitting = 0
        for place in places:
            try:
                fitting += state_of(disk, place)[0] in ("change", "done")
            except Refused:
                pass
        scores[side] = fitting / len(places)
    best = max(scores.values(), default=0)
    sides = [side for side, score in scores.items() if score == best]
    if best <= 0.5:
        raise Refused("by the bytes the chosen fixes check it is none of the four sides: another release of the game, "
                      "a changed copy, or another disk altogether. This program cannot fix it")
    if len(sides) != 1:
        raise Refused("by the bytes the chosen fixes check it fits sides " + " and ".join(map(str, sides)) +
                      " equally well, so it cannot be told which side it is. Switch fewer fixes off")
    return sides[0]


def what_it_may_be(disk, fixes):
    """For a disk whose sha256 is not known: what it is by the bytes the chosen fixes check, and what to do about it."""
    try:
        side = which_side(disk, fixes)
    except Refused as error:
        return str(error)
    states = []
    for place in (p for fix in fixes for p in fix.places if p.side == side):
        try:
            state = state_of(disk, place)[0]
        except Refused:
            state = None
        if state == "around":
            state = None
        if state is None or not place.alone:        # a saved game may hold either the old or the new bytes
            states.append(state)
    others = states.count(None)
    if others:
        return (f"by the bytes the chosen fixes check it looks like side {side}, but {others} of the {len(states)} "
                f"places hold other bytes or cannot be read: another release of the game, a changed copy, or a damaged "
                f"image. The fixes were written for the NTSC release that this program knows. --insist says which "
                f"fix does not fit")
    if "done" not in states:
        return (f"by the bytes the chosen fixes check it is side {side} of the game, not yet fixed: most likely another "
                f"dump of the same disk, or a copy with your own saved games. Add --insist to fix it; every byte that "
                f"a fix changes is then checked, in place of the sha256 of the whole file")
    if "change" not in states:
        return (f"by the bytes the chosen fixes check it is side {side} with every chosen fix in it already: a copy "
                f"that is fixed already. Give the original image in its place")
    return (f"by the bytes the chosen fixes check it is side {side} with some of the chosen fixes in it already. "
            f"Add --insist to put in the others")


def output_path(path, out_dir):
    if out_dir:
        return os.path.join(out_dir, os.path.basename(path))
    stem, ext = os.path.splitext(path)
    return stem + "-fixed" + (ext or ".g64")


def file_identity(path):
    """What recognises a file again under another name (a link, or other capitals where those do not count)."""
    try:
        status = os.stat(path)
    except OSError:
        return None
    return status.st_dev, status.st_ino


def is_an_input(out, inputs):
    """Whether writing `out` would write one of the inputs: {real path: identity}."""
    identity = file_identity(out)
    return os.path.realpath(out) in inputs or (identity is not None and identity in inputs.values())


def original_side(path):
    """The side, 1 to 4, if the file is one of the four original disk images by its sha256; otherwise None."""
    if not os.path.isfile(path):
        return None
    digest = sha256_of(path)
    return next((side for side, known in KNOWN_DISKS.items() if known == digest), None)


def never_replace_an_original(out):
    """Raises Refused if the file that stands at `out` is one of the four original disk images. --overwrite is meant
    for fixed copies of an earlier run. With --out a fixed copy has the name of its original, so the folder may hold
    originals that are not inputs of this run."""
    side = original_side(out)
    if side is not None:
        raise Refused(f"{out} is one of the four original disk images (side {side}, by its sha256). An original is "
                      f"never replaced, with --overwrite or without. Choose another folder with --out, or move that "
                      f"file away")


def folder_can_take(out):
    """Raises Refused if the folder of `out` neither exists nor can be made, or cannot be written to as far as the
    system says beforehand. Makes nothing."""
    folder = os.path.dirname(os.path.abspath(out))
    nearest = folder
    while not os.path.lexists(nearest) and os.path.dirname(nearest) != nearest:
        nearest = os.path.dirname(nearest)
    if not os.path.isdir(nearest):
        raise Refused(f"{out} cannot be written: {nearest} is not a folder")
    if not os.access(nearest, os.W_OK | os.X_OK):
        what = "write in the folder" if nearest == folder else "make a folder in"
        raise Refused(f"{out} cannot be written: no permission to {what} {nearest}")


def folders_to_make(outs):
    """The folders that do not exist yet and that writing these files will make, the deepest first."""
    found = set()
    for out in outs:
        folder = os.path.dirname(os.path.abspath(out))
        while not os.path.lexists(folder) and os.path.dirname(folder) != folder:
            found.add(folder)
            folder = os.path.dirname(folder)
    return sorted(found, key=len, reverse=True)


def plan(paths, fixes, out_dir=None, insist=False, overwrite=False, writing=True):
    """Read and check every disk. Returns a Plan for each, or raises Refused for the first that cannot be fixed.

    With `writing` False nothing is going to be written. Everything is checked as for a run, with one difference: a
    fixed copy that exists already, where --overwrite is not given, does not stop the check. Plan.exists says so
    instead, so that the report can still be given; the caller has to say that a run would stop there."""
    plans, seen_sides, inputs = [], {}, {}
    by_hash = {digest: side for side, digest in KNOWN_DISKS.items()}
    # Every input is known before any output is looked at: an output is compared with all of them, not only with
    # those that come before it.
    for path in paths:
        if os.path.isdir(path):
            raise Refused(f"{path}: this is a folder. Give the disk images in it one by one")
        if not os.path.isfile(path):
            raise Refused(f"{path}: no such file")
        real = os.path.realpath(path)
        if real in inputs or file_identity(path) in inputs.values():
            raise Refused(f"{path}: given twice")
        inputs[real] = file_identity(path)
    for path in paths:
        name = os.path.basename(path)
        digest = sha256_of(path)
        side = by_hash.get(digest)
        try:
            disk = g64.Disk.open(path)
        except g64.G64Error as error:
            if os.path.getsize(path) in D64_SIZES:
                raise Refused(f"{name}: by its size this is a D64 image. This program reads only G64 images, which "
                              f"hold a disk bit for bit as the drive reads it. Give it G64 images of the disks") \
                    from None
            raise Refused(f"{name}: not a G64 image that can be read: {error}") from None
        if side is None:
            if not insist:
                raise Refused(f"{name}: not one of the four disk images this program knows (sha256 {digest}); "
                              f"{what_it_may_be(disk, fixes)}")
            try:
                side = which_side(disk, fixes)
            except Refused as error:
                raise Refused(f"{name}: {error}") from None
        if side in seen_sides:
            raise Refused(f"{name}: side {side} was given already, as {seen_sides[side]}")
        seen_sides[side] = name
        try:
            changes = check_side(disk, side, fixes)
        except Refused as error:
            raise Refused(f"{name} (side {side}): {error}") from None
        out = output_path(path, out_dir)
        if is_an_input(out, inputs):
            raise Refused(f"{name}: the fixed copy, {out}, would be written over an input")
        folder_can_take(out)
        exists = os.path.lexists(out)
        if exists:
            never_replace_an_original(out)
            if overwrite and (os.path.islink(out) or not os.path.isfile(out)):
                raise Refused(f"{out} is not an ordinary file, so it is not replaced")
            if writing and not overwrite:
                raise Refused(f"{out} exists already. Remove it, choose another folder, or add --overwrite")
        plans.append(Plan(path, side, digest in by_hash, disk, changes, out, list(inputs.items()), exists))
    outs = {}
    for p in plans:
        first = outs.setdefault(os.path.realpath(p.out), p)
        if first is not p:
            advice = ("Give the two inputs names that differ, or leave --out away so that each copy is written beside "
                      "its input" if out_dir else "Give the two inputs names that differ by more than their ending")
            raise Refused(f"the fixed copies of {first.path} and {p.path} would have the same name, {p.out}. {advice}")
    return plans


def write(plan_, overwrite=False):
    """Apply the changes in memory and save a new file, which g64 reads back and checks."""
    disk = plan_.disk
    by_sector = {}
    for change in plan_.to_write:
        p = change.place
        by_sector.setdefault((p.track, p.sector), []).append(p)
    for (track, sector), places in sorted(by_sector.items()):
        data = bytearray(disk.read_sector(track, sector))
        for p in places:
            assert p.is_original(bytes(data[p.position:p.position + p.size]))
            data[p.position:p.position + p.size] = p.new
        disk.write_sector(track, sector, bytes(data))
    if plan_.out and os.path.dirname(plan_.out):
        os.makedirs(os.path.dirname(plan_.out), exist_ok=True)
    if overwrite:
        never_replace_an_original(plan_.out)                            # once more, right before the file is replaced
    disk.save(plan_.out, overwrite=overwrite, inputs=plan_.inputs)      # refuses every input once more
    try:
        check_written(plan_)
    except BaseException:
        os.unlink(plan_.out)            # a copy that is not what it should be does not stay
        raise


def check_written(plan_):
    """Read the new file again: every changed place holds the new bytes, every place left alone the old ones."""
    disk = g64.Disk.open(plan_.out)
    for change in plan_.changes:
        p = change.place
        found = read_place(disk, p)
        if found != p.new:
            raise RuntimeError(f"{plan_.out}: {p.where} holds {found.hex(' ')} after writing; the file is wrong")
