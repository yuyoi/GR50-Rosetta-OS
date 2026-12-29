// No Wi-Fi on the PC
#pragma once
namespace home { static String state() { return "the simulator"; } static String scan() { return "nothing heard, this is the simulator\n"; } static void wps() {} static void forget() {} static void set(int, const String&, const String&) {} }
