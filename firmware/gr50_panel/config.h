// GR-50 Rosetta panel: pins and settings. Board: ESP32-S3 N16R8 with an external antenna. Lives inside the GR-50.
#pragma once
#include <Arduino.h>

// ---- MIDI, inside the unit, shared ground, 31250 baud. Read off the schematic (service manual p10), NOT measured yet:
//   GR-50 -> ESP   CPU TXD (5 V) at the input leg of Q7 -> 1k -> GPIO 4, and 2k from GPIO 4 to GND.  MIDI OUT keeps working.
//   ESP -> GR-50   GPIO 5 -> 1N5817 (stripe towards the ESP) -> IC3 (6N137) pin 6. R19 pulls that line up, so the back MIDI IN keeps working.
//                  The MIDI/RRC switch must be on MIDI. Nothing sorts out two senders: don't send from the back jack and the phone at the same moment.
#define PIN_MIDI_RX   4
#define PIN_MIDI_TX   5
#define MIDI_TX_INVERT false  // true = through an NPN transistor, which flips the signal

// ---- colour screen NV3007 2.79": same pins as the M-DC1 and S2000 panels
#define PIN_TFT_SDA   13
#define PIN_TFT_SCL   14
#define PIN_TFT_CS    10
#define PIN_TFT_DC    11
#define PIN_TFT_RST   12
#define PIN_TFT_BL    9
#define TFT_HZ        40000000    // 20000000 if the wires are long
#define TFT_ROTATION  3       // 1 or 3: which way up it sits in the panel
#define TFT_INVERT    false
#define TFT_RGB       true
#define TFT_BRIGHT    200     // 0-255

// ---- Wi-Fi: the ESP makes its own network, open http://192.168.4.1 on the phone. The house router goes in at /home
#define WIFI_NAME     "GR50"
#define WIFI_PASS     ""      // "" = open network. 8+ characters to lock it
