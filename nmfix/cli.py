"""python3 -m nmfix: write fixed copies of the four Neuromancer disks."""
import argparse
import os
import sys

from . import __version__
from .fixes import FIXES
from .patcher import Refused, chosen_fixes, folders_to_make, plan, write

DESCRIPTION = """\
Writes fixed copies of your own G64 images of Neuromancer (Commodore 64, NTSC, Interplay 1988). Give the four sides in
any order; each is recognised by its sha256. Your files are only read. The copies are written beside them, with
"-fixed" added to the name, or into the folder given with --out. Every fix is on unless you switch it off."""


def make_parser():
    parser = argparse.ArgumentParser(prog="python3 -m nmfix", description=DESCRIPTION,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disks", nargs="*", metavar="DISK.g64", help="one to four sides of the game")
    parser.add_argument("--out", metavar="FOLDER", help="write the fixed copies into this folder, under their own names")
    parser.add_argument("--off", metavar="NAME", action="append", default=[],
                        help="switch a fix off; give it more than once, or several names with commas")
    parser.add_argument("--list", action="store_true", help="list the fixes and stop")
    parser.add_argument("--check", action="store_true",
                        help="check the disks and say what a run would change and write, but write nothing; it ends "
                             "with the number that the run would end with")
    parser.add_argument("--insist", action="store_true",
                        help="also fix a disk that is not one of the four original images, such as another dump of "
                             "the same disks or a side 1 with your own saved games, as long as every place a fix "
                             "changes holds what the original has")
    parser.add_argument("--overwrite", action="store_true",
                        help="replace fixed copies that exist already; an input or one of the four original images "
                             "is never replaced")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def list_fixes(out):
    width = max(len(fix.name) for fix in FIXES)
    for fix in FIXES:
        state = "on " if fix.default else "off"
        print(f"{fix.name:<{width}}  {state}  {fix.summary}", file=out)


def report_check(plans, overwrite, out, err):
    """The last lines of --check: what a run with the same arguments would write. Returns what that run would end
    with, as far as can be told without writing."""
    plans = sorted(plans, key=lambda p: p.side)
    standing = [p for p in plans if p.exists and not overwrite]
    print(file=out)
    for p in plans:
        if p in standing:
            print(f"{p.out} exists already", file=out)
        elif standing:
            print(f"{p.out} would not be written", file=out)
        else:
            print(f"would replace {p.out}" if p.exists else f"would write {p.out}", file=out)
    print("Checked only; nothing was written.", file=out)
    if standing:
        n = len(standing)
        print(f"error: a run without --check would stop and write nothing: {n} of the fixed copies "
              f"exist{'s' if n == 1 else ''} already. Remove {'it' if n == 1 else 'them'}, choose another folder, or "
              f"add --overwrite", file=err)
        return 1
    return 0


def report_stop(plans, written, new_folders, err):
    """After a failure while writing: which fixed copies were written and which were not. A copy is either complete,
    read back and checked, or not there."""
    if not written:
        for folder in new_folders:          # made for the copies and still empty
            try:
                os.rmdir(folder)
            except OSError:
                pass
        print("Nothing was written.", file=err)
        return
    n = len(written)
    print(f"Stopped while writing. {n} of the {len(plans)} fixed copies {'was' if n == 1 else 'were'} written and "
          f"{'is' if n == 1 else 'are'} complete:", file=err)
    for p in written:
        print(f"  {p.out}", file=err)
    print("Not written:", file=err)
    for p in plans:
        if p not in written:
            print(f"  {p.out}", file=err)


def main(argv=None, out=sys.stdout, err=sys.stderr):
    arguments = make_parser().parse_args(argv)
    if arguments.list:
        list_fixes(out)
        return 0
    if not arguments.disks:
        print("error: give the disk images to fix (--help explains, --list shows the fixes)", file=err)
        return 2
    if len(arguments.disks) > 4:
        text = f"error: the game has four sides; give at most four disk images ({len(arguments.disks)} were given)"
        fixed = sum(os.path.splitext(name)[0].endswith("-fixed") for name in arguments.disks)
        if fixed:
            text += (f". {fixed} of them have names that end in -fixed: a pattern such as side*.g64 also takes in the "
                     f"fixed copies that an earlier run wrote")
        print(text, file=err)
        return 2
    off = [name.strip() for item in arguments.off for name in item.split(",") if name.strip()]
    try:
        fixes = chosen_fixes(off)
    except ValueError as error:
        print(f"error: {error}", file=err)
        return 2
    try:
        plans = plan(arguments.disks, fixes, arguments.out, arguments.insist, arguments.overwrite,
                     writing=not arguments.check)
    except Refused as error:
        print(f"error: {error}", file=err)
        print("Nothing was written.", file=err)
        return 1
    except OSError as error:
        print(f"error: {error}", file=err)
        print("Nothing was written.", file=err)
        return 1

    if off:
        print("Switched off: " + ", ".join(off), file=out)
    for p in sorted(plans, key=lambda p: p.side):
        how = "an original disk" if p.known else "not an original disk; every byte checked matches it"
        print(f"\n{p.path}: side {p.side}, {how}", file=out)
        names = []
        for change in p.changes:
            if change.fix.name not in names:
                names.append(change.fix.name)
        if not names:
            print("  no fix changes this side", file=out)
        for name in names:
            changes = [c for c in p.changes if c.fix.name == name]
            fix = changes[0].fix
            print(f"  {fix.name} (bug {fix.bug}): {fix.summary}", file=out)
            for c in changes:
                pl = c.place
                n = c.differing
                what = (f"{n} byte{'s' if n > 1 else ''} changed" if c.state == "change"
                        else "already as fixed, left alone")
                print(f"    track {pl.track} sector {pl.sector}: {pl.where}: {what}", file=out)
    if arguments.check:
        return report_check(plans, arguments.overwrite, out, err)
    print(file=out)
    plans = sorted(plans, key=lambda p: p.side)
    new_folders = folders_to_make(p.out for p in plans)
    written = []
    for p in plans:
        try:
            write(p, arguments.overwrite)
        except (Exception, KeyboardInterrupt) as error:
            text = str(error) or ("interrupted" if isinstance(error, KeyboardInterrupt) else type(error).__name__)
            print("error: " + (text if p.out in text else f"{p.out}: {text}"), file=err)
            report_stop(plans, written, new_folders, err)
            return 1
        written.append(p)
        count = sum(c.differing for c in p.to_write)
        print(f"wrote {p.out}: {count} byte{'s' if count != 1 else ''} changed", file=out)
    return 0
