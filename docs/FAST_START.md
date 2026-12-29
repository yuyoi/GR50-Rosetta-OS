# How the notes got faster

**All numbers here are from the emulator**, fed with 277 real recorded notes from an ordinary guitar, not from a GK pickup. On the real GR-50 only the playing feel has been checked so far.

## What held it up

The GR-50 gets the time between the peaks of each string and works out the pitch from that. Stock waits for two level readings at least 4 ms apart, and on strings 1 to 3 for two equal periods on top. Only then does the note start.

## OS 0.6

It looks at every half wave, starts one period after the pick was seen, and puts the pitch right while the note is already sounding.

Pick to note, middle value in ms, all patches on FAST:

| String | Stock | 0.6 |
|---|---|---|
| 1 | 11.7 | 7.6 |
| 2 | 13.6 | 9.0 |
| 3 | 14.1 | 10.0 |
| 4 | 14.3 | 11.8 |
| 5 | 16.6 | 14.7 |
| 6 | 18.7 | 15.1 |
| all | 14.3 | 10.2 |

**The price:** more notes start a little off and get pulled in. First pitch off by more than 0.6 semitones: 6.5 % stock, 18 % FAST. The right pitch is still there sooner, 11.2 ms against 14.8.

| Setting | All strings, ms | First pitch off by > 0.6 semitones |
|---|---|---|
| SAFE | 11.7 | 8.3 % |
| FAST | 10.2 | 18 % |
| WILD | 8.9 | 35 % |

These come from the first 0.6. The fixed one in this repo measured 10.3 ms for all strings.

## Drop B

Stock stops listening 3.2 semitones under standard tuning, so in drop B the open low string stays silent. We felt that on the real unit. 0.6 goes 5.2 semitones down, and 7.2 on the low string.

## OS 0.8, not burned yet

With all six strings ringing, one round of the main loop goes from 1.4 to about 8 ms, because every voice is updated in turn and a new pick waits for that. 0.8 looks for a waiting pick between two voices.

| Pick to all voices started, five other strings ringing | 0.6 | 0.8 |
|---|---|---|
| average | 16.5 ms | 12.3 ms |
| slowest 10 % | 23.2 ms | 16.6 ms |

Measured on 0.7. 0.8 is the same code with one byte put right.

**The price:** double starts within 12 ms go from 2 % to 6 % of the notes. Not solved.

**0.7 has a fault, never burn it.** Its string meter switched the interrupts off while it was writing, MIDI bytes got lost, and a tone could be stored one place off. In the emulator 0.7 got 106 of 200 test messages wrong. 0.6 and 0.8 got all 200 right.

## Known weak spots

- String 6 sometimes tracks an octave up when the octave in the sound is much louder than the ground note. Stock does that too.
- Very soft palm mutes often don't start at all. Stock is a little worse there.
- How much the six coils of a real GK hear each other is not measured. That is what the string meter is for.

## Repeat it

`tools/emu/cut_notes.py` cuts the notes out of Guitar-TECHS (CC BY 4.0, download it yourself). `note_speed.py` makes the table, `hold.py` checks that notes keep ringing, `budget.py` shows where the time goes, `chords.py` is the stress test. Run `note_speed.py` and `hold.py` after every change to the tracking.
