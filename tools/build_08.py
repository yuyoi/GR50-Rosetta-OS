"""CANDIDATE, nothing burned. OS 0.8 = 0.7 with ONE program byte changed.   python -I tools/build_08.py   -> build_rom/os_0.8_candidate/gr50_rosetta_merged.bin (+ A_EVEN, B_ODD)
The fault in 0.7: the string meter (F9) shut the interrupts off while it wrote its 22 bytes into the MIDI OUT queue. That takes longer than two MIDI bytes last, so now and then a byte coming in was lost.
If that byte was a 0 the checksum still fits, and the GR-50 stores the rest of the message one place off, in battery memory too (emulator: about 1 of 5 long messages sent right behind an F9).
The fix: no DI there. Every sender of MIDI OUT runs in the main loop, one after the other, and Roland's PUT (157F) guards itself, so nothing can get in between.
Wave list for wave set 4: tools/build_set4_os.py build_rom/os_0.8_candidate/gr50_rosetta_merged.bin (this build does not touch the list)"""
import os, sys, hashlib; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_07 as B7; R = B7.R; OUT = os.path.join(R.OUT, "os_0.8_candidate"); VERSION = b"Rosetta 0.8/1.10"
WAS = bytes([0x15, 0x1C, 0xC7, 1, *R.w(B7.MET), 0x1C, 0xFA, 0xB1, 0xF0, 0x1C])      # count down, DI, F0
def build():
    o7, _ = B7.build(); rom = bytearray(o7); a = rom.find(WAS, 0x1C000); assert a > 0 and rom.find(WAS, a + 1) < 0; rom[a + 7] = 0xFD                  # DI -> NOP. The EI at the end stays, it is on anyway
    assert rom[0x1177:0x1187] == B7.VERSION; rom[0x1177:0x1187] = VERSION; d = [i for i in range(len(rom)) if rom[i] != o7[i]]; assert len(d) == 2 and not any(0x8400 <= i < 0x9000 for i in d); return bytes(rom), d
if __name__ == "__main__":
    rom, d = build(); os.makedirs(OUT, exist_ok=True); print("bytes that differ from 0.7:", " ".join("%05X" % i for i in d))
    for n, x in (("A_EVEN", rom[0::2]), ("B_ODD", rom[1::2]), ("merged", rom)): open(os.path.join(OUT, "gr50_rosetta_%s.bin" % n), "wb").write(x); print("%-7s %6d bytes  md5 %s" % (n, len(x), hashlib.md5(x).hexdigest()))
