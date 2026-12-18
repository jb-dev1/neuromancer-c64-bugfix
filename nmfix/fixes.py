"""The known disks and the fixes.

This file holds no disk image, file, picture or text of the game. For each change it holds the place on the disk (side,
track, sector and the position of the first byte in that sector), the original bytes that are checked there, and the new
bytes. Where a change replaces more than a few original bytes, only their sha256 is kept, so that the check needs no copy
of them. Around a place of one or two bytes the bytes on either side are checked too, and of those only a sha256 is
kept. The new bytes of clock-am-pm and lawyer-fee are mostly the game's own instructions in another order; the README
counts them. The memory address in each note says where the bytes are when the game runs, for anyone who wants to look
them up in a disassembly. BUGS.md tells the story of each bug.
"""
import hashlib
from dataclasses import dataclass, field

# The four sides of the NTSC release (Interplay, 1988) as G64 images: side number, sha256 of the file.
KNOWN_DISKS = {
    1: "ae9af55018f0d94216c0b433b0772908d53a34e45121a2414b06d7a10bf02386",
    2: "6392b3b94737f43f5ed30f4328b6625af2305673ca1e9fc084890376f8ed2356",
    3: "83db450f107a135f24d5e241ccb28d7d342c67e4d7927f96f62ac6742f79c164",
    4: "baeb627090dbd81264688588ce71a99527ee1d4304069d2e4ebf3222f4656322",
}


@dataclass(frozen=True)
class Place:
    """Bytes at one place on one side. `old` is what the original disk holds, `new` what the fix writes. For a longer run
    of the game's own bytes `old` is None and `old_sha256` is the sha256 of the original run instead."""
    side: int
    track: int
    sector: int
    position: int       # of the first byte, 0-255, within the 256 bytes of the sector
    old: bytes
    new: bytes
    where: str          # what the place is, for the report
    alone: bool = False # True for a saved game: it may already hold `new` while the other places of the fix do not
    old_sha256: str = None
    # A place that checks only one or two bytes could fit by chance on a disk that is not the original. Such a place
    # also checks the run from `before` bytes before it to `after` bytes after it, in the same sector: `around_sha256`
    # is the sha256 of that run on the original disk.
    before: int = 0
    after: int = 0
    around_sha256: str = None

    @property
    def size(self):
        return len(self.new)

    def is_original(self, found):
        if self.old is not None:
            return found == self.old
        return hashlib.sha256(found).hexdigest() == self.old_sha256

    def surroundings_are_original(self, sector):
        """Whether the run around the place, in the 256 bytes of its sector, is the original's. The place itself may
        hold the old bytes or the new ones: the run is taken as it was before the fix."""
        if self.around_sha256 is None:
            return True
        end = self.position + self.size
        run = sector[self.position - self.before:self.position] + self.old + sector[end:end + self.after]
        return hashlib.sha256(run).hexdigest() == self.around_sha256

    def expected(self):
        """The original bytes for a report, or how they are known."""
        return self.old.hex(" ") if self.old is not None else f"the original {self.size} bytes (sha256 {self.old_sha256})"

    def __post_init__(self):
        if self.old is None:
            assert len(self.old_sha256 or "") == 64 and hashlib.sha256(self.new).hexdigest() != self.old_sha256
        else:
            assert self.old_sha256 is None and len(self.old) == len(self.new) and self.old != self.new
        assert 0 <= self.position and self.position + self.size <= 256
        if self.around_sha256 is None:
            assert not self.before and not self.after
        else:
            assert self.old is not None and len(self.around_sha256) == 64 and self.before + self.after > 0
            assert 0 <= self.position - self.before and self.position + self.size + self.after <= 256


@dataclass(frozen=True)
class Fix:
    name: str           # the name used to switch it off
    bug: int            # the number of its entry in BUGS.md
    summary: str        # one line for the user
    places: tuple = field(default_factory=tuple)
    default: bool = True


def _p(side, track, sector, position, old, new, where, alone=False, around=None, before=16, after=16):
    """A place whose original bytes are kept. `around` is the sha256 of the 16 bytes before it, its own original
    bytes and the 16 bytes after it. The run is shorter on a side where another place of the fix is closer than that:
    it never reaches into another place."""
    return Place(side, track, sector, position, bytes.fromhex(old), bytes.fromhex(new), where, alone,
                 before=before if around else 0, after=after if around else 0, around_sha256=around)


def _h(side, track, sector, position, old_sha256, new, where):
    """A place whose original bytes are checked by their sha256 only."""
    return Place(side, track, sector, position, None, bytes.fromhex(new), where, old_sha256=old_sha256)


FIXES = (
    Fix("deck-number", 5,
        "A deck just bought is remembered by its own number, so the game no longer treats it as a 24-program deck "
        "until a deck is picked from the items list.",
        (_p(2, 1, 1, 13, "8d43c1", "8e43c1", "shop program, $750B: store X, the item, instead of A, its kind"),
         _p(3, 1, 1, 13, "8d43c1", "8e43c1", "shop program, copy on side 3, $750B"))),
    Fix("hardware-repair-level", 4,
        "Hardware Repair uses its own skill level instead of the version of the last program worked on with Debug.",
        (_p(2, 1, 12, 160, "0777", "04c3", "skills program, $779D: read $C304, the skill's level, instead of $7707",
            around="d8266e0dadb4253b530b27253b1607c1afaeba46abf5662c21b8c9d83abf1c78"),
         _p(3, 1, 12, 160, "0777", "04c3", "skills program, copy on side 3, $779D",
            around="d8266e0dadb4253b530b27253b1607c1afaeba46abf5662c21b8c9d83abf1c78"),
         _p(4, 3, 3, 160, "0777", "04c3", "skills program, copy on side 4, $779D",
            around="d8266e0dadb4253b530b27253b1607c1afaeba46abf5662c21b8c9d83abf1c78"))),
    Fix("kgb-analysis", 7,
        "Dixie Flatline and Rombo say KGB is unknown, as Toshiro Mifune and the player's own Software Analysis do, "
        "instead of taking it for a chess program.",
        (_p(2, 4, 10, 202, "16", "0b", "Dixie Flatline's ROM program, $0AC8: test for kind 11, not 22",
            around="cb6229e7f5f45d5b1ba3d7472397f49349906cb5ce261d1a792b2aaaffc71bf9"),
         _p(2, 5, 1, 202, "16", "0b", "Rombo's ROM program, $0AC8: test for kind 11, not 22",
            around="cb6229e7f5f45d5b1ba3d7472397f49349906cb5ce261d1a792b2aaaffc71bf9"))),
    Fix("dixie-monitor-sound", 8,
        "Dixie Flatline's Monitor Mode plays its proper sound, like the other two ROM constructs, instead of sound "
        "numbers that do not exist.",
        (_p(2, 4, 11, 241, "20c285", "eaeaea", "Dixie Flatline's ROM program, $0BEF: remove the extra call"),)),
    Fix("larry-moe-reply", 10,
        "Larry Moe answers the Panther Moderns question with a line that fits it, which the game holds and never "
        "uses, instead of one that does not fit.",
        (_p(2, 16, 11, 235, "24", "1c", "room 11 script, $F0E9: line 28 instead of 36",
            around="4a9f67f5aee85c2f8598e554de267f46e9a74d156b95bc8b47aac4fcff7c52b5"),)),
    Fix("street48-exit", 15,
        "Street 48 loses its hidden way down to the island. Also in the four saved games on side 1, so that loading "
        "one does not bring it back.",
        (_p(1, 3, 20, 134, "ff33312c", "ff33ff2c", "world table, $C884: location 48 has no exit down"),
         _p(1, 4, 14, 134, "ff33312c", "ff33ff2c", "saved game 1", alone=True),
         _p(1, 5, 2, 134, "ff33312c", "ff33ff2c", "saved game 2", alone=True),
         _p(1, 5, 11, 134, "ff33312c", "ff33ff2c", "saved game 3", alone=True),
         _p(1, 5, 20, 134, "ff33312c", "ff33ff2c", "saved game 4", alone=True))),
    Fix("hosaka-paycheck-message", 23,
        "Hosaka's message that there are no more paychecks is shown, on each pay day after the second and last "
        "paycheck, and the game no longer writes into memory it does not own.",
        (_p(3, 22, 15, 112, "10", "f0", "room 56 program, $F06C: store into $F080, not $1080",
            around="a569e65d7d23f614cba1eb8897c1d0c3c6e086815e3fd5303d01f7b612543d5f"),)),
    Fix("armorall-refill", 25,
        "ArmorAll 1 to 3 fill the shield up, instead of usually stopping short.",
        (_p(1, 33, 10, 67, "04", "0f", "ICE fight program, $E140: keep the new low byte when the high byte is 7",
            around="dfd199a8633f8a0864ca1be39a5eda167e9bbe92d2db1cec86f5e62bb0964593"),)),
    Fix("asano-prices", 30,
        "In Asano's cheaper list the 188BJB costs 1,120 and Hiki Gaeru 1,600: 0.8 times their full prices, like "
        "every other deck there.",
        (_p(3, 12, 14, 199, "7805", "6004", "room 43 price list, $F2C5: 188BJB",
            around="7b4a9f24f758f8dc6804c5c56ebfe9e24ba9979df61fc5ed2c196d2c74c3d425", after=10),
         _p(3, 12, 14, 211, "6004", "4006", "room 43 price list, $F2D1: Hiki Gaeru",
            around="97cc58320cd861278d42f03bdc035f1b463366067f6528c39632ee881cca8d19", before=10))),
    Fix("zion-topic", 24,
        "Asking about ZION at Zion or on Maelcum's tug gets the usual answer for an unknown topic, instead of "
        "garbled letters.",
        (_p(2, 15, 10, 57, "0c", "0b", "room 10 program, $F137: 11 topic words, not 12",
            around="f5ccbe295d43b510ed580de5571e9826fd022a1ad183b53313753fedb7f1bb59"),
         _p(2, 23, 16, 229, "09", "08", "room 19 program, $F0E3: 8 topic words, not 9",
            around="ef2c664812fda3fd90f0bfd03f862d08b5580a61ad1bf415f2d6533606ada9f4"))),
    Fix("ice-breaking", 11,
        "The ICE Breaking skill does something: while it is the skill in use, each hit on ICE gets extra damage.",
        (_p(1, 33, 9, 65, "a503c905d0038d10fa", "ad44c149058d10faea",
            "ICE fight program, $E03F: look at $C144, the skill in use, instead of $03"),
         _p(1, 8, 0, 52, "f0", "d0", "cyberspace program, $1532: the bonus when $FA10 is 0",
            around="4df1472b8db9693e6cc5d0d79aef701c1df26a2676c21ea4eb7707200ce1727d"))),
    Fix("island-fight-return", 22,
        "Dying in the last fight, or leaving it by Evasion, no longer freezes the game when the fight began on the "
        "island: the player wakes in the Body Shop, or is back on the island after leaving the grid.",
        (_p(1, 1, 7, 201, "4c", "20", "engine, $48C7: call the start of the fight instead of jumping to it, so that "
            "the return after the fight comes back to the main loop",
            around="48b57c5695908e6483a8a0f27bef4c367cd74fd8a262ee3b5a9670ee3c687b98"),)),
    Fix("music-menu-exit", 29,
        "Leaving the Musicianship menu with X no longer counts as playing a tune badly. Playing a tune counts as "
        "before.",
        (_p(2, 1, 15, 213, "2143", "667b", "skills program, $7AD2: the exit goes to the new lines at $7B66",
            around="950c2ee5ee187504940f235085d25c278588e0c0ad09a3fc58281687067cc2c6"),
         _h(2, 1, 16, 104, "90f8f59c0d8a062e1feaee5efecff4dda4660569e790d63772dd73826084a643",
            "ad45c1c9ffd0038d44c14c2143",
            "skills program, $7B66, unused bytes at the end of the file: if no tune was played ($C145 is still $FF, "
            "which only X leaves), no skill in use ($C144 = $FF); then the exit as before"),
         _p(3, 1, 15, 213, "2143", "667b", "skills program, copy on side 3, $7AD2",
            around="950c2ee5ee187504940f235085d25c278588e0c0ad09a3fc58281687067cc2c6"),
         _h(3, 1, 16, 104, "90f8f59c0d8a062e1feaee5efecff4dda4660569e790d63772dd73826084a643",
            "ad45c1c9ffd0038d44c14c2143",
            "skills program, copy on side 3, $7B66"),
         _p(4, 3, 6, 213, "2143", "667b", "skills program, copy on side 4, $7AD2",
            around="950c2ee5ee187504940f235085d25c278588e0c0ad09a3fc58281687067cc2c6"),
         _h(4, 3, 7, 104, "90f8f59c0d8a062e1feaee5efecff4dda4660569e790d63772dd73826084a643",
            "ad45c1c9ffd0038d44c14c2143",
            "skills program, copy on side 4, $7B66"))),
    Fix("lawyer-fee", 31,
        "The lawyer in the Justice Booth checks the credits again when he takes his fee. From a player who has given "
        "them away in the meantime no fee is taken, instead of a fee that turns the credits into 16.7 million.",
        (_h(2, 7, 16, 207, "a4196dd22cab4a89e300370c552b665bbedeaebadbe6efaf40cfb94cdc7926ad",
            "208ef1100a8d3cc38c3bc38e3ac360a94c856660",
            "room 2 program, $F0CD: the fee is taken only if the check passes; otherwise the script goes on at $F04F, "
            "where the player has refused the lawyer"),
         _h(2, 7, 17, 116, "f22a81fed5ef3c991ade112146efcb2e45fed9e86593234024425d3d34c4e32b",
            "a9228504ac19c1c8ee3fc1ad3fc1c904d0038ca8c1c901d0038ca7c138ad3ac3e9faaaad3bc3e900a8ad3cc3e9006ea6f160",
            "room 2 program, $F172: the entry routine, rearranged so that its check of the credits ($F18E) is a "
            "routine the fee uses too"))),
    Fix("villa-drain-death", 32,
        "A death in cyberspace switches off the drain of the Villa Straylight, so that it does not go on in every "
        "room after the player wakes in the Body Shop.",
        (_p(1, 7, 0, 156, "ad6bc1", "20691a", "cyberspace program, $749A: call $1A69 instead of reading the dead flag"),
         _h(1, 8, 5, 107, "2e69047223c2afff5aecb3a801c61f40b8e76114d3e795c269b57ffb6517381b",
            "ad6bc1f008a9008db9c1ad6bc160",
            "cyberspace program at $1000, $1A69, the start of a routine that nothing calls: read the dead flag; if "
            "it is set, switch the drain ($C1B9) off"))),
    Fix("new-game-on-grid", 35,
        "Starting a new game from the disk menu while travelling in cyberspace no longer stops the program; it "
        "ends the way loading a saved game there does.",
        (_p(1, 3, 18, 44, "e6bd18", "4cc673", "engine part 2, $C02A: end New game with the last steps of Load game "
            "($73C6), which leave the grid properly"),)),
    Fix("clock-am-pm", 27,
        "The clock's am or pm is right at once, instead of one redraw late (\"12:00 am\" at noon).",
        (_h(1, 1, 9, 112, "83faac561b16415fd0c972a1346a66c6b0679159ce63b35b9ec3eceeeeabbf0f",
            "a261ad18c1c90cf0089008e90cc90cf002a2708ec74a48ae17c120eb558cc44a8ec54aa204a012209052c34a68ea",
            "engine, $4A6E: the am/pm letter is worked out before the time line is printed, the same "
            "instructions in another order"),)),
)

BY_NAME = {fix.name: fix for fix in FIXES}
assert len(BY_NAME) == len(FIXES)
