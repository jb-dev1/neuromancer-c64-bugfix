# neuromancer-c64-bugfix

Fixes bugs in your own disk images of *Neuromancer* for the Commodore 64 (NTSC, Interplay, 1988). You give it the four
sides of the game as G64 files; it writes fixed copies and never changes your files.

The aim is the game as its developers meant it. For some bugs the game's own code shows what was meant, and the fix is
certain. For others the fix is a reading of the code, or a choice. The table of fixes says which is which, every fix can
be switched off by name, and [BUGS.md](BUGS.md) tells the story of each bug: what the player sees, the cause, and how
the fix works. It also lists the bugs that are not fixed, and things that look like bugs and are not.

This project is not connected with the makers, publishers or owners of *Neuromancer*. It holds no disk image and links
to none. You need your own disks.

## What of the game is in this repository

No disk image, no file and no picture of the game, and of its text only what the clock shows at noon and at midnight
and the names of two entries of the disk menu, which BUGS.md needs to describe two bugs. It does hold a little of the
game's program code, and this is how much:

- **Original bytes, kept as checks: 69.** At 28 of the 35 places it changes, the program holds the bytes that the
  original disk has there, 1 to 9 at a place, and compares them before it writes. Several places are the same code in
  another copy of a program; counted once, it is 41 bytes.
- **At the other 7 places, only a sha256.** These are longer runs, 13 to 50 bytes. The program holds the sha256 of the
  original run and not the run. The same goes for the bytes around each of the 17 places that check only one or two
  bytes: 16 on either side, or 10 where another place of the same fix is that near.
- **New bytes: 238**, or 184 if a change that is made to several copies of the same code is counted once. Most are a
  changed number, a changed address or a few new instructions. Two fixes are different. `clock-am-pm` and `lawyer-fee`
  repair a routine by putting its own instructions into another order, so their new bytes are mostly the game's own
  code: 15 of the 20 instructions of the new clock routine, with the two bytes of an address that follow one of them
  (39 of its 46 bytes), and 18 of the 23 instructions of the lawyer's new entry routine (41 of its 50 bytes) stand
  unchanged in the original routine. Whoever reads the table can put those two original routines together again.
- **The sha256 of the four original disk images**, to recognise them.

On the disks, 213 bytes change, out of the 699,392 bytes in the sectors of the four sides.

## What it needs

- Python 3.10 or later. Nothing else: it uses only the standard library.
- The four sides of the NTSC release as G64 images. These are the ones it knows (sha256):

  | Side | sha256 of the original image |
  |---|---|
  | 1 | `ae9af55018f0d94216c0b433b0772908d53a34e45121a2414b06d7a10bf02386` |
  | 2 | `6392b3b94737f43f5ed30f4328b6625af2305673ca1e9fc084890376f8ed2356` |
  | 3 | `83db450f107a135f24d5e241ccb28d7d342c67e4d7927f96f62ac6742f79c164` |
  | 4 | `baeb627090dbd81264688588ce71a99527ee1d4304069d2e4ebf3222f4656322` |

  If your images are good but have other sha256 values, see "Known limits": they need `--insist`.

## How to run it

From the folder of this repository:

```
python3 -m nmfix side1.g64 side2.g64 side3.g64 side4.g64
```

The sides can be given in any order and under any names; each is recognised by its sha256. One to four can be given.
The fixed copies are written beside them, with `-fixed` added to the name (`side1-fixed.g64` ...). To write them into a
folder instead, under the names of the originals:

```
python3 -m nmfix side1.g64 side2.g64 side3.g64 side4.g64 --out fixed
```

Name the four files one by one. A pattern such as `side*.g64` also matches fixed copies that are already there.

The program says, for every disk, which fixes it applied and which sectors changed. With every fix on, the fixed copies
of the four known images are these files:

  | Side | sha256 of the fixed copy |
  |---|---|
  | 1 | `ba9bb3505f08ae2a84f75d6705f7498190fe37fa502863e28a79808398fd8ec1` |
  | 2 | `f84d4052ac33aa95aa1645dd9db8bd44159737f926741b58b112dffd3b2d1765` |
  | 3 | `2d5935072058c6e0c1a961a7fe1a7e7ff99a3e0a32d90854d41c30e4ddaaa626` |
  | 4 | `04d581c5978f1ce3e2446e4c2a5c566a791f07bae25068ccd9bbdcb2f8834935` |

Then use the fixed copies as you used the originals. They were tested in the VICE emulator only; see "Known limits"
before you write them to real disks.

| Option | What it does |
|---|---|
| `--list` | Lists the fixes, with their names |
| `--off NAME` | Switches a fix off. Give it more than once, or several names with commas: `--off street48-exit,ice-breaking` |
| `--check` | Checks the disks and says what a run with the same options would change and write, but writes nothing. It ends with the number that run would end with, as far as that can be told without writing |
| `--out FOLDER` | Writes the fixed copies into this folder |
| `--overwrite` | Replaces fixed copies that exist already. An input is never written, even then, and a file that is one of the four original images above is never replaced |
| `--insist` | Also fixes a disk that is not one of the four known images, as long as every place that a fix changes still holds what the original has there. For another dump of the same disks, and for a side 1 with your own saved games |
| `--version` | Says which version of the program this is |

It ends with 0 when it has done what was asked, with 1 when a disk was refused or a file could not be written, and with
2 when the command line was wrong. With `--check` it ends with 1 where the run would: also when a fixed copy exists
already and `--overwrite` is not given, because a run then stops and writes nothing.

A run can still fail while it writes, for example when the disk is full. It then says which fixed copies were written
and which were not. A copy that it lists as written is complete, and the file it failed on is removed.

**What it promises.** Your files are only read. Before anything is written, every disk is checked at every place a fix
changes: the original bytes themselves, or for a longer run their sha256, and around a place of one or two bytes also
the bytes on either side of it. If one place is not as expected, or a sector cannot be read cleanly, nothing is written
for any of the disks, and the program says which fix and which place, so that you can switch that fix off. A disk it
does not know is refused, with a line on what it may be, unless you add `--insist`. Each new file is read back after it
is written: only the intended bytes and their sector checksums differ from your file, and every other bit is the same.

**To undo,** use your original images again: they are untouched. A fix cannot be taken out of a fixed copy. To have
the game without one fix, run the program on the originals again with `--off NAME`.

## The fixes

All are on unless you switch them off. "Bug" is the number of the entry in [BUGS.md](BUGS.md). "How sure" says what
the fix rests on:

- **certain**: the game's own code shows what was meant, for example because another copy of the same routine does it
  right;
- **fault certain**: the fault is certainly not meant (the game stops, or hands out millions of credits), but what
  happens in its place is this project's choice, named in BUGS.md;
- **a reading**: the code fits the fix, but nothing in the game says that this was meant.

| Name | Bug | What changes for the player | Disk | How sure |
|---|---|---|---|---|
| `deck-number` | 5 | A deck just bought is remembered by its own number, so the game no longer treats it as a 24-program deck until you pick a deck from your items. | 2, 3 | certain |
| `hardware-repair-level` | 4 | Hardware Repair works at its own skill level, instead of the version of the last program you worked on with Debug. | 2, 3, 4 | certain |
| `kgb-analysis` | 7 | Dixie Flatline and Rombo call KGB unknown, as Toshiro Mifune and your own Software Analysis do, instead of taking it for a chess program. | 2 | certain |
| `dixie-monitor-sound` | 8 | Dixie Flatline's Monitor Mode plays its proper sound, like the other two ROM constructs, instead of sound numbers that do not exist. | 2 | certain |
| `larry-moe-reply` | 10 | Larry Moe answers the question about the Panther Moderns with a line that fits it, which the game holds and never uses, instead of one that does not fit. | 2 | a reading |
| `street48-exit` | 15 | Street 48 loses its hidden way down to the island. | 1 | a reading |
| `hosaka-paycheck-message` | 23 | Hosaka's line that there are no more paychecks is shown, on every pay day after the second and last paycheck. The game no longer writes into memory that is not its own. | 3 | certain |
| `armorall-refill` | 25 | ArmorAll 1.0 to 3.0 fill your shield up, instead of usually stopping short of full. | 1 | certain |
| `asano-prices` | 30 | In Asano's cheaper list the 188BJB costs 1,120 and the Hiki Gaeru 1,600: 0.8 times their full prices, like every other deck there. | 3 | a reading |
| `zion-topic` | 24 | Asking about ZION at Zion or on Maelcum's tug gets the usual answer for a topic the person knows nothing about, instead of garbled letters. | 2 | fault certain |
| `ice-breaking` | 11 | The ICE Breaking skill does something: while it is your skill in use, each hit of an icebreaker or a virus on ICE does extra damage, more at higher levels. | 1 | a reading |
| `island-fight-return` | 22 | Dying in the last fight, or leaving it by Evasion, no longer stops the game when the fight began on the island. You wake in the Body Shop, or after leaving the grid you are back on the island. | 1 | fault certain |
| `music-menu-exit` | 29 | Leaving the Musicianship menu with X no longer counts as playing a tune badly, so the elder of Zion no longer sends you away for it. Playing a tune counts as before. | 2, 3, 4 | fault certain |
| `lawyer-fee` | 31 | The lawyer in the Justice Booth checks your credits again when he takes his fee. If you have given them away in the meantime, no fee is taken, instead of a fee that turns your credits into 16.7 million. | 2 | fault certain |
| `villa-drain-death` | 32 | Dying in cyberspace after jacking in at the Villa Straylight switches its drain off, so you no longer go on losing constitution in every room. | 1 | fault certain |
| `new-game-on-grid` | 35 | Starting a new game from the disk menu while travelling in cyberspace works, as loading a saved game there does, instead of stopping the game. | 1 | fault certain |
| `clock-am-pm` | 27 | The clock's am or pm is right at once, instead of one redraw late ("12:00 am" at noon for a minute). | 1 | certain |

Some of these change how you play. `street48-exit` closes a walk to the island where the game ends. `lawyer-fee` closes
a way to 16.7 million credits. `ice-breaking` and `armorall-refill` make fights with ICE easier than they are in the
game as it shipped. Switch them off if you want the game as it was.

**Saved games.** A saved game holds the table of locations, so the `street48-exit` change reaches new games only. The
four saved games on the original side 1 already lack that way down, so they need no change. If you run the program
with `--insist` on a side 1 that holds games you saved yourself, it removes the way down in those saved games as well.
Every other fix changes the game's programs, which are read from the disk each time, so it does not depend on the
saved game. One old saved game was tried; see "How it was tested".

**Where new code goes.** Most fixes change a few bytes where they are. Four need more:

- `music-menu-exit` puts thirteen bytes at the end of the skills program, in bytes that are loaded with it and that
  nothing was found to read;
- `villa-drain-death` puts fourteen bytes at the start of a routine in the cyberspace program that nothing was found
  to call;
- `lawyer-fee` and `clock-am-pm` rearrange the instructions of the routines they fix, so that the new ones fit where
  the old ones were.

`ice-breaking` needs no room at all: it stores the opposite result in the same nine bytes and turns round the one
test that reads it. BUGS.md has the details.

## Not fixed

Eight known bugs are left as they are. The numbers are those of [BUGS.md](BUGS.md), which has the cause of each.

| Bug | What goes wrong | Why it is left |
|---|---|---|
| 3 | Ratz refuses a payment of 256 to 301 credits and gives it back. | Harmless: nothing is lost. The fix needs a longer test in his script. |
| 12 | While a key is held down, the game stands still. | It is how the game reads keys. Changing it means writing that part again. |
| 14 | A second Slow can, by luck, hold off the next hit of the ICE for about 255 passes of the fight. | The fix is one byte, but it would only make the ICE harder, and this project chose not to do that. |
| 17 | After an arrest, Armitage's reward of 10,000 can be collected again. | Nobody knows what was meant. Both small fixes that were looked at have a side effect. |
| 26 | With more than 65,535 credits, the World Chess membership may be refused. | Harmless: nothing is lost. The fix needs new code. |
| 28 | The Psychoanalysis skill fails more often at each higher level. | Nobody knows what was meant. Turning the test round would make it fail 67 to 84 times in 100. |
| 33 | After a death on the island, every jack leads straight to the last fight. | Nobody knows what the game should do in its place. |
| 34 | BattleChess 2.0 can never be used against Greystoke, though the fight has code for it. | Letting it be used would open a second way past Greystoke, and may disturb World Chess, which uses the program too. |

## Known limits

- **Only one dump is recognised.** The four sha256 above are those of one G64 dump of the NTSC disks. A G64 file holds
  a disk bit by bit as it was read, so another good dump of the same disks is another file with another sha256. The
  program refuses it as unknown and tells you to add `--insist`. With `--insist` the whole file is no longer checked,
  only the places: so damage somewhere else on such a disk is copied to the fixed copy without a word.
- **G64 only.** A D64 is refused. So is any other release of the game: the fixes were written for this one, and
  nothing is known here about any other.
- **One emulator only.** The fixed disks were tested in one build of the VICE emulator, version 3.10 with an addition
  for remote control, as an NTSC machine with true drive emulation. They were not tried on a real Commodore 64, with a
  real drive or written back to real disks, and not in any other emulator. The copy protection of the disks was not
  studied. The program changes only the contents of 30 sectors and their checksums and leaves every other bit of the
  images as it is.
- **Not cycle for cycle the same.** Several fixes change how long the game's code runs: each pass of a fight with ICE
  takes 4 processor cycles more (`ice-breaking`), each pass of the cyberspace loop 15 more (`villa-drain-death`). A
  list of key presses recorded on the original disks was seen to stop giving the same game on the fixed ones.
- **`lawyer-fee`, when the credits are short at the moment of payment.** No fee is taken and the credits stay as they
  are. The talk that follows is mixed: the lawyer answers as he answers a player who turns him down, and the judge
  goes on as in a trial with a lawyer. This much was seen in the emulator. From reading the two scripts, and not from
  a run: the fine is the same 500 credits as in either kind of trial. The game has no line for a player who cannot pay
  after saying yes, so what happens here is a choice.
- **`hosaka-paycheck-message`: when the line appears.** Hosaka pays twice. The line that there are no more paychecks
  comes on the first pay day after that, a week or more after the second paycheck, and on every pay day that follows.
  It does not come with the last paycheck itself.
- **`island-fight-return`, after an Evasion.** In the one test of this, the game ran on and the island came back with
  only the player's figure on it. Why nothing else was drawn was not looked into. The Evasion in that test was set by
  hand.
- **`ice-breaking` stays on.** From reading the code, not from a test: the skill stays in use until you enter a room
  or pick another skill, so one pick can last for several fights.
- **`--out` keeps the names.** In a folder given with `--out`, a fixed copy has the name of its original. Keep the two
  folders apart. With `--overwrite` the program replaces what stands under that name. It refuses when that file is one
  of the four original images it knows by their sha256; another dump of your disks it cannot tell from an old fixed
  copy, and replaces it.
- **Python.** Written for Python 3.10 or later. It has been run with Python 3.12 on Linux only.

## How it was tested

**The program.** `python3 -m unittest` runs the tests on made-up disks. On copies of the four original images the
program changes 213 bytes in 30 sectors (78, 95, 23 and 17 on sides 1 to 4), each of them a byte of a named fix. In the
files that is 330 bytes; the sizes stay the same. This was counted by the program and again by scripts written apart
from it.

**Each fix, in the emulator.** Each fix was tried at the situation of its bug, on the original disks and on the fixed
ones: the originals show the fault, the fixed copies do not. These situations were set up and not played to. The test
started from a saved state or from a recorded start of the game, set values in memory by hand (credits, skills, the
clock) and in most cases sent the processor straight to the code that loads a room. The keys that set the bug off
were mostly real key presses. Some results are a value read from
memory and not something seen on the screen: for `kgb-analysis` the branch taken, for `dixie-monitor-sound` the number
handed to the sound routine (in a room, not in cyberspace), for `deck-number` the number stored. For
`island-fight-return` the Evasion was not carried out; its result was set by hand. So was the death for
`villa-drain-death`. `hardware-repair-level` was tested with the skill's level and the debugged version set by hand,
never by using Debug and then Hardware Repair as a player would.

**A second time.** Twelve fixes were tried again with test scripts written apart from the first ones. Two more had
their second look in the whole game below: `zion-topic`, whose fixed answer came on the screen, and `deck-number`, of
which only the number stored in memory was read. Three have had only their first test, by the tests written together
with the fix: `kgb-analysis`, `larry-moe-reply` and `asano-prices`.

**Beside the bug.** For every fix, an ordinary use of the same code was run on both sets of disks and gave the same
values, except where the fix is meant to differ. These scenes were set up by hand too, and for five fixes they were
thin (`hardware-repair-level`, `dixie-monitor-sound`, `deck-number`, `asano-prices`, `lawyer-fee`).

**A whole game.** One game was taken from power-on into the closing text on the fixed disks, by key presses and
changes of the disk side only: no value set in memory, no saved state, no saved game. It was not played by hand. A
program put the key presses together, used saved states of the emulator to take back attempts that failed, and took
the first 38 % of the game from key presses recorded earlier on the original disks. The finished list replays the same
game every time in that emulator; it ends two messages before the last one. In that game five fixes showed their fixed
behaviour (`clock-am-pm`, `zion-topic`, `music-menu-exit`, `ice-breaking` and `armorall-refill`). The changed code of
four more ran with nothing different to see on the screen. For `deck-number` the number stored in memory after a
purchase was the deck's own. The other three ran on their ordinary path (`island-fight-return` with the fight won,
`lawyer-fee` with the fee paid, `villa-drain-death` with no death). The other eight showed nothing: six
never came up, the way down from street 48 was never tried, and Hosaka paid once, which looks the same on both sets of
disks.

**An old saved game.** One game saved on the original disks was loaded from a side 1 fixed with `--insist`, and the
player walked between rooms for a few minutes. Old saved games have had no other test.

**Not tested:** real hardware, any other emulator, reaching a bug by playing to it, and any Python but 3.12.

## Tests

```
python3 -m unittest
```

The tests need no part of the game. They make up disks with the right original bytes at the right places and random
bytes everywhere else, and check the program against them. Where the program knows original bytes by their sha256
only, the tests make up those bytes too, and the sha256 to go with them. They check, among other things: a wrong disk,
a byte that does not match, other bytes around a place that matches, a damaged sector, each fix switched off, inputs
that must stay as they were, an output that exists already or would be an input, and a disk given twice.

Because of that, these tests cannot tell whether the real table fits the real disks. If you have the four original
images, name their folder and six more tests run:

```
NMFIX_ORIGINAL_DISKS=/folder/with/the/four/images python3 -m unittest
```

They copy the images into a temporary folder, work on the copies and check at the end that your files are as they
were. They check, among other things, that the fixed copies have the sha256 values given above.

## Where the parts come from

`nmfix/g64.py`, which reads and writes the sectors of G64 images, and `tests/c64re/testdisk.py`, which makes the test
disks, are unchanged copies of two files from the author's own toolkit for Commodore 64 disks, which is not yet
published. Their own help texts still call them by their names there, `c64re.g64` and `c64re.testdisk`.
`tests/c64re/g64.py` only hands the copy of `g64.py` to `testdisk.py`.

## Licence

MIT; see [LICENSE](LICENSE). The licence covers this program. *Neuromancer* itself is not part of this repository and
not covered by it.
