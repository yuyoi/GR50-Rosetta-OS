/* The effects chip (HG61H20R36F) in C: the same steps as boss_reverb.py (port of Sergey V. Mikayev's interpreter, LGPL-2.1+), about 200 times faster. Built and checked by fx4_lib.py.
   guard = 0: the sum is limited to 16 bits at every add (what boss_reverb.py does). guard = 1: the sum has spare bits and is limited only when it is written, sent out or turned round.
   Nobody has measured which one the real chip does, so every new program must sound the same with both. */
#include <stdint.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif
static inline int32_t lim(int32_t v){ return v > 32767 ? 32767 : v < -32768 ? -32768 : v; }
/* prog: 256 bytes per frame-program, which[n] = program index used in frame n (steps the program like the CPU could), saw[n] = 1,2,4,8. in/out interleaved L,R. ram = 16384 ints, st = pos,acc,sh,carry. peak[64] = biggest |sum| seen after each step (before limiting: over 32767 = it was limited there) */
API void run(const uint8_t *rom, const int32_t *base, const uint8_t *saw, const int32_t *in, int32_t *out, int32_t n, int32_t *ram, int32_t *st, int32_t guard, int32_t *peak){
    int32_t pos = st[0], acc = st[1], sh = st[2], car = st[3];
    for(int32_t f = 0; f < n; f++){
        const uint8_t *p = rom + base[f]; int sw = saw[f]; int32_t inl = lim(in[2*f]) >> 1, inr = lim(in[2*f+1]) >> 1, ol = 0, or_ = 0;
        for(int s = 0; s < 64; s++, p += 4){
            if(s == 47) or_ = lim(acc); else if(s == 56) ol = lim(acc);
            uint8_t b1 = p[1], b2 = p[2], b3 = p[3]; int32_t a = (pos + (p[0] | b2 << 8)) & 0x3FFF, ns = sh >> 1, nc = sh < 0 ? sh & 1 : 0;
            if(!(b1 & 2)){ int32_t v = b1 & 1 ? (s < 32 ? inr : inl) : lim(acc); ram[a] = v; if(!(b1 & 4)){ ns = v; car = 0; nc = 0; } }
            else if(!(b1 & 4)){ ns = ram[a]; car = 0; nc = 0; }
            if(!(b1 & 0x10)) acc = 0;
            if((((b1 >> 4) & 14) | b2 >> 7) & sw){ acc += sh + car; if(peak && (acc > peak[s] || -acc > peak[s])) peak[s] = acc < 0 ? -acc : acc; if(!guard || b1 & 8) acc = lim(acc); if(b1 & 8) acc = ~acc; }
            car = nc; sh = ns;
            if(!(b3 & 0x10)) acc = 0;
            if((((b3 >> 4) & 14) | ((b2 >> 6) & 1)) & sw){ acc += sh + car; if(peak && (acc > peak[s] || -acc > peak[s])) peak[s] = acc < 0 ? -acc : acc; if(!guard || b3 & 8) acc = lim(acc); if(b3 & 8) acc = ~acc; }
            car = sh < 0 ? sh & 1 : 0; sh >>= 1;
        }
        pos = (pos + 1) & 0x3FFF; out[2*f] = ol; out[2*f+1] = or_;
    }
    st[0] = pos; st[1] = acc; st[2] = sh; st[3] = car;
}
