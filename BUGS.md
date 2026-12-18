# The bugs of Neuromancer for the Commodore 64

This is a list of what the Commodore 64 disks of *Neuromancer* (NTSC, Interplay, 1988) do where that looks unintended:
25 bugs, each with what the player sees and the cause. The program in this repository fixes 17 of them, and for those
the entry also says how the fix works. The other 8 say why they are left. At the end are 10 things that were taken for
bugs and are not.

**How to read it.**

- The numbers are labels and nothing more: 1 to 35, in the order the entries were first written down. The program and
  the README use the same numbers.
- An address such as `$48C7` is where the code or the value is in memory when the game runs. "Side 1 T3/S20" is the
  side of the game, the track and the sector on the disk.
- *How it is known* says what an entry rests on. **Code**: read from the bytes on the disks. **Emulator**: seen in the
  VICE emulator. **Emulator, set by hand**: seen in the emulator after values were written into memory to reach the
  case, without playing to it. **Simulator**: the game's own routine run by itself in a small 6502 simulator.
- *How sure* is given for the fixed bugs. **Certain**: the game's own code shows what was meant. **Fault certain**:
  the fault is not meant, but what happens in its place is a choice made here. **A reading**: the code fits the fix,
  and nothing in the game says that this was meant.

| # | Bug | Fix |
|---|---|---|
| 4 | Hardware Repair uses the wrong level | `hardware-repair-level` |
| 5 | A deck just bought is taken for another | `deck-number` |
| 7 | Two ROM constructs take KGB for a chess program | `kgb-analysis` |
| 8 | Dixie Flatline's Monitor Mode asks for sounds that do not exist | `dixie-monitor-sound` |
| 10 | Larry Moe answers with the wrong line | `larry-moe-reply` |
| 11 | The ICE Breaking skill adds no damage | `ice-breaking` |
| 15 | Street 48 has a way down to the island | `street48-exit` |
| 22 | The last fight stops the game if it began on the island and is not won | `island-fight-return` |
| 23 | Hosaka never says that the paychecks have ended | `hosaka-paycheck-message` |
| 24 | ZION as a topic gets garbled letters | `zion-topic` |
| 25 | ArmorAll 1.0 to 3.0 stop short of a full shield | `armorall-refill` |
| 27 | The clock's am or pm is one redraw late | `clock-am-pm` |
| 29 | Leaving the menu of tunes with X counts as playing badly | `music-menu-exit` |
| 30 | Two decks have the wrong price in Asano's cheaper list | `asano-prices` |
| 31 | The lawyer can be paid with credits the player no longer has | `lawyer-fee` |
| 32 | The drain of the Villa Straylight goes on after a death in cyberspace | `villa-drain-death` |
| 35 | A new game started on the cyberspace grid stops the game | `new-game-on-grid` |
| 3 | Ratz refuses some payments that are large enough | not fixed |
| 12 | A held key stops the game | not fixed |
| 14 | A second Slow can hold off the ICE for a long time | not fixed |
| 17 | An arrest lets Armitage's reward be paid again | not fixed |
| 26 | World Chess looks at part of the credits only | not fixed |
| 28 | A better Psychoanalysis fails more often | not fixed |
| 33 | After a death on the island every jack leads to the last fight | not fixed |
| 34 | BattleChess 2.0 can never be used against Greystoke | not fixed |

---

## Fixed

### 4. Hardware Repair uses the wrong level

**What the player sees.** Hardware Repair mends a deck or the CyberEyes only up to a limit of damage, as Debug does
for programs. But the limit does not follow the level of Hardware Repair. It follows the version number of the last
program the player picked in Debug: after a program of version 3 everything can be repaired, after one of version 1
only half as much damage, and from version 4 on the limit is whatever byte follows in memory.

**Cause.** The skills program takes the limit from a table of four entries at `$7708`. The index should be the
skill's own level, which the game keeps at `$C304`. The instruction at `$779D` reads `$7707`, where Debug has left the
version of the program it last worked on. A version above 3 reads past the table into the code behind it.

**The fix.** `hardware-repair-level` changes the two bytes of the address, so that the instruction reads `$C304`. The
skills program is on the disks three times (side 2 T1/S12, side 3 T1/S12, side 4 T3/S3); all three are changed.

**How sure.** Certain: Debug takes its own limit from its own level in just this way.
*How it is known:* code; emulator, set by hand.

### 5. A deck just bought is taken for another

**What the player sees.** After buying a deck, the game treats it as a deck with room for 24 programs, whatever was
bought. This lasts until the player picks a deck from the list of items.

**Cause.** The game keeps the number of the deck in use at `$C143`. When a deck is picked from the items, the engine
stores the item's number there (`$6780`). The shop program stores into the same byte after a purchase, at `$750B`, but
from the wrong register: A holds the kind of the thing bought (`$80`, "a deck"), and the item's number is in X.

**The fix.** `deck-number` changes one opcode, from "store A" to "store X". The next instruction loads A afresh, so
nothing else is touched. The shop program is on sides 2 and 3 (T1/S1); both copies are changed.

**How sure.** Certain. *How it is known:* code; emulator, set by hand: after a purchase `$C143` held `$80` on the
original disks and the number of the deck on the fixed ones.

### 7. Two ROM constructs take KGB for a chess program

**What the player sees.** Asked to analyse the program KGB, Dixie Flatline and Rombo take it for a chess program.
Toshiro Mifune and the player's own Software Analysis call it unknown.

**Cause.** Software Analysis sorts programs by a class number. The player's skill doubles that number before it
compares, and tests for 18 and 22: classes 9 and 11, the two that are to be called unknown. The constructs have their
own copy of the routine, which does not double. There the first test was changed to 9, and the second was left at 22
(`$0AC7`). A class number is at most 15, so that test can never be true, and KGB, the only program of class 11, falls
through to a table it does not belong to. Toshiro's program has one more test, for KGB itself, in front of these, and
so gives the right answer.

**The fix.** `kgb-analysis` changes the 22 to 11 in Dixie's program (side 2 T4/S10) and in Rombo's (side 2 T5/S1).
No other program has class 11, so nothing else changes.

**How sure.** Certain. *How it is known:* code; emulator, set by hand: the test was seen to take the "unknown" branch
on the fixed disks. The words on the screen were not looked at.

### 8. Dixie Flatline's Monitor Mode asks for sounds that do not exist

**What the player sees.** Not known for sure. With the other two constructs Monitor Mode plays a sound. With Dixie
Flatline the game is asked for a sound that it does not have.

**Cause.** Dixie's program loads the number of the sound and then, before it plays it, calls the sound driver
directly (`$0BEF`, a call to `$85C2`). The call comes back with another value in A, and that value is then passed on
as the number of the sound: 38 in a room, 86 in cyberspace. The game has 26 sounds. Rombo's and Toshiro's programs do
not have this call.

**The fix.** `dixie-monitor-sound` replaces the three bytes of the call by three instructions that do nothing (side
2 T4/S11).

**How sure.** Certain. *How it is known:* code; emulator, set by hand, in a room only: the number passed on was 38 on
the original disks and 4 on the fixed ones. The case in cyberspace was not run.

### 10. Larry Moe answers with the wrong line

**What the player sees.** In the talk that the CopTalk skill opens with Larry Moe, the player asks about the Panther
Moderns. Larry answers with a line that has nothing to do with it, and the two replies that are offered next do not
follow from it.

**Cause.** The script of the room speaks line 36 at this point (`$F0E8`). Line 28 of the same room is spoken by no
script at all. It is a refusal to talk to the police, and it stands in the text right before the two replies that
are offered next. Line 36 is also spoken at another point of the script. It looks as if 36 was entered here for 28.

**The fix.** `larry-moe-reply` changes the line number from 36 to 28 (one byte, side 2 T16/S11).

**What is left.** One of the two replies sends the script back to the list of questions without a line of speech.
The list does not open, because the last reply is still stored, and the script runs on to the same line again, as
often as that reply is chosen. Nobody knows what Larry should say there, so it is left; with the fix the line that
repeats is line 28.

**How sure.** A reading. *How it is known:* code and the text of the room; emulator, set by hand: the number of the
line spoken was 36 on the original disks and 28 on the fixed ones.

### 11. The ICE Breaking skill adds no damage

**What the player sees.** The skill can be bought, it can be picked in cyberspace, and its level rises with every
zone cleared. It never makes a hit on ICE any stronger.

**Cause.** The code for the extra damage is there (`$152F`-`$1551`, in the cyberspace program that loads at `$1000`):
for each level of the skill one more die of 4 to 7 points on every hit. It runs only when a flag at `$FA10` is set.
The fight program sets that flag at the start of every pass of a fight (`$E03F`) if the byte at `$03` is 5. Byte `$03`
is the shape number of a figure in a room, and it is never 5 there. Five is the number of the ICE Breaking skill, and
picking a skill puts its number into `$C144`, the skill in use.

**The fix.** `ice-breaking` makes the test look at `$C144`. That instruction is one byte longer than the old one, and
there is no spare byte. So the fix does it the other way round, inside the same nine bytes (side 1 T33/S9): it stores
"skill in use, exclusive-or 5" in the flag, which is 0 exactly when the skill is ICE Breaking, and the one place that
reads the flag has its test turned round (one byte at `$1532`, side 1 T8/S0). The flag has no other reader. It has
one other writer: the set-up of a fight clears it together with the bytes around it (`$1F30`), and with the fix a
cleared flag means "skill in use". That does no harm, because the fight program writes the flag at the start of every
pass, before any hit can land.

**What to know.**

- The skill stays in use until the player enters a room or picks another skill, so one pick can last for several
  fights. This is from reading the code and was not tried.
- From the code, the bonus matters against ICE only: icebreakers do no damage to an AI.
- Every pass of a fight takes 4 processor cycles more than before.
- This fix makes every fight with ICE easier than in the game as it shipped, for a player who uses the skill.

**How sure.** A reading. The dice are there, they count the skill's level, and the test compares with the skill's
own number: the skill was surely meant to add damage. That `$C144` was the byte meant is a guess that fits. No other
release of the game was looked at. *How it is known:* code; emulator, set by hand: with the skill in use, a hit got
as many extra dice as the level that was set (1, 3 and 4 were tried), and none on the original disks.

### 15. Street 48 has a way down to the island

**What the player sees.** From the bottom of street 48 the player can walk down, and stands on the island where
the game ends, without having met Neuromancer in cyberspace.

**Cause.** The table of locations gives each location four exits: up, right, down and left. For location 48 the
exit down holds 49, the island (`$C886`), and the room has a working zone for it. Nothing closes it.

Two things go with it. The island has an exit back up to 48 that can never be taken: its zone lies on the bottom line
of the walking area, where the player arrives, and a way up is only tested on the top line. And the island lets the
player go when a count reaches 4; each of the skills won from the AIs counts once when it is used there. Arriving in
the normal way starts that count at 1; walking in starts it at 0, so one more skill is needed. A death in the fight
that follows stops the game (entry 22).

The four saved games that are on the original side 1 are all alike: a new game, but with an earlier form of the
table. There the exit is missing. So the exit came late and went into the table for new games only. That fits a
shortcut which the developers made for themselves and left in. It could also have been put there on purpose. Nothing
in the code or the text of the game settles it.

**The fix.** `street48-exit` sets the exit to "none" in the table for new games (one byte, side 1 T3/S20). A saved
game carries its own copy of the table, so the fix reaches new games only. The program also looks at the same byte in
the four saved games on side 1. On an original disk they need no change. On a side 1 with the player's own saved games,
given with `--insist`, the exit is removed in those too.

**How sure.** A reading. *How it is known:* code; the walk down was seen in the emulator on the original disks, and
on the fixed ones the player stays in street 48.

### 22. The last fight stops the game if it began on the island and is not won

**What the player sees.** The fight with Neuromancer normally begins on the island, when the player has used enough
skills there. If the player dies in a fight that began so, the Body Shop is drawn and nothing responds any more. If
the player leaves the fight by Evasion, the game goes on in cyberspace; when the grid is left, the island is drawn
without its figures and nothing responds.

**Cause.** When the count of the island reaches 4, the main loop starts the fight by a jump (`$48C7`) to the routine
that enters cyberspace (`$BF56`). That routine ends with a return, as a routine that was called. The jump is inside a
subroutine of the main loop, so the return goes one level too high: into the code that handles the icons (`$4848`),
which takes a left-over value for the number of an icon and jumps to a place that is not code. When cyberspace is
entered from a deck, the same routine is reached one call deeper, and the return is right.

**The fix.** `island-fight-return` turns the jump into a call (one byte, side 1 T1/S7). The return then comes back to
the next instruction of the main loop. The fight has set the count back to 0, so it does not begin again. A fight that
is won goes through the same byte, and still leads to the ending.

**How sure.** Fault certain. The remedy copies what the game does for a deck. *How it is known:* code and emulator.
On the fixed disks the death was the enemy's own hit on a player set to his last point, and the game ran on in the
Body Shop. The Evasion was not carried out: its result was set by hand. After it the island came back with only the
player's figure on it, and the game ran on; why nothing else was drawn was not looked into.

### 23. Hosaka never says that the paychecks have ended

**What the player sees.** Hosaka pays its employee twice. On every later pay day it prints the same line as with a
paycheck, and pays nothing.

**Cause.** The room's program chooses between two messages: 2 when it has paid, 3 when both paychecks are gone. It
puts the choice into the instruction that prints the message, at `$F080`. The store is written as `$1080` (`$F06C`),
so the choice never arrives, message 2 is printed every time, and a byte of whatever program lies at `$1080` is
overwritten on every pay day.

**The fix.** `hosaka-paycheck-message` corrects the high byte of the address (side 3 T22/S15).

**When the line appears.** Not with the last paycheck. It comes on the first pay day after it, a week or more later,
and on every pay day after that.

**How sure.** Certain. *How it is known:* code; emulator, set by hand: message 2 with a paycheck, message 3 after the
second, and `$1080` left alone.

### 24. ZION as a topic gets garbled letters

**What the player sees.** Asked about ZION, the elder of Zion answers with a dozen letters that mean nothing, always
the same ones. Maelcum, on his tug, answers with other garbage that changes from time to time. The talk then goes on
as usual.

**Cause.** Each of the two rooms has a list of topic words and a table with one answer for each. In both rooms the
table is one byte short: 12 words and 11 answers in Zion, 9 and 8 on the tug. ZION is the last word in both. Its
answer is read from the byte after the table, which is the first letter of the word list. As a number that letter
is 66, and the rooms have no message 66. The game unpacks "text" from wherever that leads: for the elder a piece of
the program, for Maelcum a piece of picture memory.

**The fix.** `zion-topic` lowers the number of words by one in both rooms (`$F137` in room 10, side 2 T15/S10;
`$F0E3` in room 19, side 2 T23/S16). ZION is then no longer a word these two know, and they give the answer they give
to any topic they know nothing about.

**How sure.** Fault certain. The game holds no answer about ZION for these two, so the real one cannot be put back.
*How it is known:* code and emulator.

### 25. ArmorAll 1.0 to 3.0 stop short of a full shield

**What the player sees.** ArmorAll refills the shield during a fight. With versions 1.0 to 3.0 the shield usually
stops rising somewhere in its top eighth, short of full. Version 4.0 fills it.

**Cause.** The shield is a number of two bytes with a ceiling of `$07FF` (`$C1A5`, `$C1A6`). Each pass, ArmorAll adds
34, 68, 136 or 272 for versions 1 to 4. When the high byte of the sum comes out as exactly 7, the code takes a branch
(`$E140`) to a place that loads the old low byte again and then compares the wrong register, so the old low byte is
stored back. From then on a pass changes nothing, unless the low byte overflows, and then the shield is full. With 34
a pass, that needs a low byte of 222 or more. Version 4.0 adds to the high byte itself and gets there.

**The fix.** `armorall-refill` changes the target of that branch (one byte, side 1 T33/S10), so that with a high
byte of 7 the new low byte is stored. Above 7 the ceiling works as before.

**How sure.** Certain. *How it is known:* code and emulator. This fix makes fights a little easier than in the game
as it shipped.

### 27. The clock's am or pm is one redraw late

**What the player sees.** At noon the clock says "12:00 am", and a minute later "12:01 pm". At midnight it is wrong
the other way round for a minute.

**Cause.** The routine that draws the time (`$4A6E`) prints the line first and works out the letter after it. So the
letter on the screen is the one from the redraw before, normally a game minute earlier. Choosing the status icon
draws the box twice, and there the wrong letter is gone at once. It stays for a whole minute when the letter changes
while the time is on the screen.

**The fix.** `clock-am-pm` puts the routine's own instructions into another order, in the same 46 bytes (side 1 T1/S9):
first the letter, then the line. The hour has to be kept on the stack while the minutes are printed, which takes two
more bytes. The room for them comes from two instructions of the old test that were not needed: a second compare whose
answer the first one had given, and a "set carry" where the carry is always set. That frees three bytes; the one left
over is an instruction that does nothing. The old and the new order were compared for all 256 values the hour byte can
hold: they give the same letter and the same hour.

**How sure.** Certain. *How it is known:* code and emulator: "12:00 pm" at noon and "12:00 am" at midnight from the
first redraw.

### 29. Leaving the menu of tunes with X counts as playing badly

**What the player sees.** The elder of Zion wants to hear one tune, Dub. Any other tune displeases him, and the third
time he sends the player away. Opening the Musicianship menu and leaving it with X, without playing anything, counts
as a wrong tune too.

**Cause.** The menu of skills marks Musicianship as the skill in use (`$C144` = 15) before the menu of tunes opens,
and keeps that mark afterwards. The menu of tunes sets the tune to "none" (`$C145` = `$FF`) when it opens. X leaves
with the mark still set and the tune still "none". The elder's script sees the skill, sees a tune that is not Dub, and
counts it.

**The fix.** Both ways out of the menu, X and a tune played, end in one jump at `$7AD2`. `music-menu-exit` sends that
jump to thirteen new bytes at `$7B66`, which take the mark away only if the tune is still "none", and then leave as
before. A tune played stores its number before it reaches the jump, so only X is changed. A first form of this fix
took the mark away on every way out; that also undid the playing of a tune, and Dub no longer opened the way to
Maelcum's tug. Hence the test.

The new bytes need room. The skills program is loaded as a file of 2,045 bytes, to `$7400`-`$7BFC`. Its last text ends
at `$7B65`, and the bytes after it look like memory that was never written. No instruction of the skills program or of
the engine was found to refer to them. In the emulator none of them was read or run while the menu of each skill that
uses this program was opened and left again; of those skills only Musicianship was used in full. That is a search and a
few scenes, not a proof. All three copies of the program are changed (side 2 T1/S15-16, side 3 T1/S15-16, side 4
T3/S6-7).

**How sure.** Fault certain. *How it is known:* code and emulator: each tune leaves the two bytes as on the original
disks, X clears the mark, Dub in Zion leads to the tug, and X three times no longer sends the player away.

### 30. Two decks have the wrong price in Asano's cheaper list

**What the player sees.** Asano has a second list in which every deck costs 0.8 times its full price. Two rows break
the rule. The Hiki Gaeru, 2,000 in full, costs 1,120, which is 0.8 times the full price of another deck, the 188BJB.
The 188BJB is not reduced at all and costs its full 1,400.

**Cause.** Two numbers in the list (room 43, the list at `$F2BB`). It looks as if the reduced price of the 188BJB was
entered in the row of the Hiki Gaeru.

**The fix.** `asano-prices` sets the 188BJB to 1,120 and the Hiki Gaeru to 1,600 (four bytes, side 3 T12/S14). One
price goes down and one goes up.

**How sure.** A reading: it rests on the pattern of the other prices and on nothing else. *How it is known:* the
list on the disk; emulator, set by hand: the credits taken were 1,400 and 1,120 on the original disks, 1,120 and 1,600
on the fixed ones.

### 31. The lawyer can be paid with credits the player no longer has

**What the player sees.** In the Justice Booth a lawyer offers his help for 250 credits, but only to a player who
carries that much. Between the player's "yes" and the payment there is a moment, about a quarter of a second, in which
the list of items can be opened and the credits given away. The fee is taken all the same, the number falls below
zero, and the player has more than 16.7 million credits.

**Cause.** The routine that runs on entering the room (`$F172`) works out whether the player has 250 credits and
keeps the answer for the scripts. The routine that takes the fee (`$F0CD`) subtracts 250 and does not look again.
Credits are a number of three bytes without a sign, so less than nothing is a very large number.

**The fix.** `lawyer-fee` makes the fee look again, without any spare room (side 2 T7/S16-17). The entry routine
is put into another order, so that its subtraction stands at its end and can be called on its own (`$F18E`). It gives
back the credits less 250 and says whether they were enough. The entry runs into it as before; the fee now calls it
too, and stores the result only if the credits were enough. The day stamps and the count of trials are set as before.

**When the credits are short.** No fee is taken and the credits stay as they are. The fee routine then moves the
lawyer's script to the place where it goes for a player who turns the lawyer down. The judge's script runs beside
the lawyer's and has by then taken its path for a trial with a lawyer, so the talk that follows is mixed: the lawyer
answers as to a refusal, the judge goes on as with a lawyer. Seen in the emulator as far as the judge's next
question. From reading the scripts: the fine is the same 500 credits on both paths. The game has no line for a player
who cannot pay after saying yes, so this is a choice. Other choices were possible.

**How sure.** Fault certain. *How it is known:* code and emulator. On the original disks: 300 credits, 200 given
away, 16,777,066 after the fee. On the fixed ones the 100 stay. With 300 or 250 credits the fee is taken as before,
and with fewer the lawyer does not offer himself, as before. The moment of giving away was set by hand.

### 32. The drain of the Villa Straylight goes on after a death in cyberspace

**What the player sees.** In the Villa Straylight the player loses constitution all the time. A player who jacks in
there and dies in cyberspace wakes in the Body Shop and goes on losing it, in every room, until he has been to the
Villa or the island again and has left it in the normal way.

**Cause.** The drain is a flag (`$C1B9`). It is switched off by the routines that run when the Villa or the island is
left. A death in cyberspace takes the player to the Body Shop without running them.

**The fix.** The loop of cyberspace reads the "dead" flag on every pass (`$749A`). `villa-drain-death` turns that
read into a call to fourteen new bytes, which read the flag, switch the drain off if it is set, and read it once more
for the test that follows the call (side 1 T7/S0 and T8/S5).

The new bytes stand at `$1A69`, in the other cyberspace program, the one that loads at `$1000`. That is the start of a
routine of 129 bytes which nothing calls: no call, jump or table entry that leads to it was found on any of the four
sides, and it was neither read nor run in the emulator during travel on the grid, a fight with ICE and the last
fight. That is a search and a few scenes, not a proof. The rest of the old routine is left behind, unused.

**What to know.** Every pass of the cyberspace loop takes 15 processor cycles more. A death in the Villa that
does not happen in cyberspace is not touched.

**How sure.** Fault certain. *How it is known:* code; emulator, with the "dead" flag set by hand: the drain stays on
with the original disks and is off with the fixed ones.

### 35. A new game started on the cyberspace grid stops the game

**What the player sees.** The disk menu can be opened while travelling in cyberspace. "New game" there asks for the
name as usual. Then the grid stays on the screen and nothing responds. "Load game" at the same place works.

**Cause.** A new game ends by entering the first room the way any change of room does (`$C02A`), and that begins
with the "leave" routine of the room the player is in. On the grid there is no room: pictures lie where that routine
would be. Loading a game ends with the same steps, but first looks whether the cyberspace program is in memory and,
if it is, leaves it properly (`$73C6`).

**The fix.** `new-game-on-grid` ends "New game" with a jump to those last steps of "Load game" (three bytes, side 1
T3/S18). In a room they do what the old bytes did.

**How sure.** Fault certain. The remedy is the game's own way out, borrowed from the menu entry beside it. *How it
is known:* code and emulator: from the grid, the new game starts in the first room.

---

## Not fixed

### 3. Ratz refuses some payments that are large enough

**What the player sees.** The player owes Ratz 46 credits. Ratz takes 46 or more, but a payment of 256 to 301 credits
is refused and given back.

**Cause.** His script compares the low byte of the amount only (room 0, `$F039`). Any amount whose remainder after
division by 256 is below 46 looks too small.

**Why it is left.** Nothing is lost by it, and a right comparison is longer than the one in the script.
*How it is known:* code; emulator, set by hand.

### 12. A held key stops the game

**What the player sees.** As long as a key that the game knows is held down, nothing moves, in rooms and in fights.

**Cause.** The routine for menus and keys waits until the key is let go before it acts on it (`$580E`, `$593D`), and
the main loop waits with it. Only the raster interrupt goes on.

**Why it is left.** It is how the game reads keys. A fix would be a new input routine. *How it is known:* code and
emulator.

### 14. A second Slow can hold off the ICE for a long time

**What the player sees.** Rarely, after Slow is launched a second time in a fight, the ICE does not hit again for a
very long while.

**Cause.** The shot of the ICE moves one step when a counter (`$E504`) is equal to the attack period (`$E1A9`). Slow
sets the period to its strength plus one. A Slow that is used up has strength 1, so launching it again can lower the
period, for example from 3 to 2. If the counter stands at 2 at that moment, it has already passed the new value, and
must count through all 256 values before the shot moves again. It needs a shot in flight and the right pass: for a
change from 3 to 2, one pass in three.

**Why it is left.** The fix would be one byte, "equal" into "at least". It would only take a piece of luck away
from the player, and this project chose not to make the ICE harder. *How it is known:* simulator.

### 17. An arrest lets Armitage's reward be paid again

**What the player sees.** Armitage's message pays 10,000 credits, once. The Lawbot outside the Matrix Restaurant
arrests a player who comes by on the day of the payment. After that arrest the message pays another 10,000, and so on
after each such arrest.

**Cause.** The payment is made only while a day stamp (`$C171`) is 0, and then sets it. The Lawbot's script uses the
stamp to know the day, and clears it when it arrests (room 44, `$F035`).

**Why it is left.** What was meant is unknown. Two small changes were looked at, and each has a side effect of its
own: one leaves a wrong date on the board, the other leads to a second arrest. *How it is known:* code and emulator:
2,000 credits, then 12,000, then 22,000 after an arrest and a trial.

### 26. World Chess looks at part of the credits only

**What the player sees.** A player with more than 65,535 credits may be told that he cannot afford the membership of
World Chess, which costs very little. With 65,540 credits, for example, it is refused. When the purchase goes
through, the amount taken is right.

**Cause.** Credits are three bytes. The purchase (`$1102` and `$1119` in that database's program) subtracts the price
from the lower two and tests the borrow at that point, before the third byte has had its turn.

**Why it is left.** Nothing is lost by it, and the fix needs new code. *How it is known:* code.

### 28. A better Psychoanalysis fails more often

**What the player sees.** The skill fails about 16 times in 100 at level 1, and 20, 25 and 33 times at levels 2, 3
and 4. Every level bought makes it worse.

**Cause.** It fails when a random byte is below 42, 51, 64 or 85, by level (`$E305`-`$E308`, table at `$E33E`).

**Why it is left.** The four numbers are a sixth, a fifth, a quarter and a third of 256. That would fit a chance to
succeed which was then tested the wrong way round. But turning the test round makes the skill fail 67 to 84 times in
100, which does not look meant either. Nobody knows. *How it is known:* code.

### 33. After a death on the island every jack leads to the last fight

**What the player sees.** A player who dies on the island wakes in the Body Shop. The next time he enters
cyberspace, from any jack, there is no grid: Neuromancer asks how he got off the island, and the last fight begins.

**Cause.** The count of the island (`$C14D`) keeps its value of 1 to 3 after the death, and the code that enters
cyberspace takes any such value for "on the island" (`$743B`-`$743E`, `$16F2`).

**Why it is left.** Clearing the count would be easy. What the game should do with such a player is not known.
*How it is known:* code; emulator, with the count set by hand.

### 34. BattleChess 2.0 can never be used against Greystoke

**What the player sees.** One AI, Greystoke, can only be beaten with one program, Hemlock. BattleChess 2.0 answers
that nothing happens, wherever it is launched.

**Cause.** The fight has a routine for programs of this kind (`$102F`-`$1042`), and by it BattleChess 2.0 would beat
Greystoke as Hemlock does. But the list of programs puts BattleChess 2.0 among those that work in databases only
(`$6E54`-`$6E64`), so it never reaches the fight. Only the World Chess database uses it, through a list of its own.

**Why it is left.** Letting it into the fight would open a second way past Greystoke, and may disturb World Chess.
Whether that was ever meant is not known. *How it is known:* code and emulator.

---

## Not bugs

Ten things that were reported or suspected as bugs, and what was found.

- **18. "The ICE wakes up only on pass 128 of a fight."** It wakes on pass 128 (`$E06C`) or as soon as the player's
  first program lands, whichever is first: an icebreaker (`$1341`), a virus (`$13CC`), Slow or Jammies (`$1441`). A
  program takes about 61 passes to land. *Code.*
- **19. "Slow does not slow a shot that is under way."** It does. The code is easy to misread: one instruction
  changes the number inside the instruction after it. Without Slow the hits come 61 passes apart; with Slow of
  strength 1 to 5 they come 102, 141, 184, 220 and 258 passes apart. *Emulator.* (Entry 14 is a real fault in the
  same code.)
- **20. "Jammies of strength 8 would not freeze the ICE at all."** True of the arithmetic, which multiplies the
  strength by 32 in one byte (`$145B`). But the highest Jammies in the game is 4.0. *Code, and the lists of programs
  that can be had.*
- **21. "The key that picks Comlink ends up in the link code."** The menu with two choices, link code or cyberspace,
  appears only with Comlink 6.0 or later on a deck that can reach cyberspace (`$745A`-`$746B`). In every other case
  the prompt for the code opens at once, and the next key belongs to it. *Code.*
- **2. "The button does not bring the pointer back after Walk."** It does. The main loop looks for the button once
  per pass, every 7 frames, and switches the pointer on (`$488D`-`$489D`). A test that waits a shorter time, while
  the figure is still walking, misses it. *Code.*
- **6. "Two databases have a password that cannot be typed."** True: it is stored in small letters, which the
  keyboard routine cannot produce. The Sequencer program enters it, so that is the intended way in. *Code and the key
  tables.*
- **9. "An empty password gets in."** It does not: the line input refuses an empty line (`$57A5`). *Code.*
- **1, 13, 16.** Three things that turned out to be behaviour of the emulator while a script drove it, and not of the
  game.
