#include <setjmp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef uint32_t u32;
static u32 r0, r1, r2, r3, r4, r5, r6, r7, r8, r9, r10, fp, ip, sp, lr;
static u32 lhs, rhs, base;
static unsigned char mem[0x100000];
static jmp_buf done;
static int error_code;

static void fail(int code) {
    error_code = code;
    longjmp(done, 2);
}

static u32 shl(u32 v, u32 n) {
    n &= 255;
    return n >= 32 ? 0 : v << n;
}

static u32 shr(u32 v, u32 n) {
    n &= 255;
    return n >= 32 ? 0 : v >> n;
}

static u32 sar(u32 v, u32 n) {
    n &= 255;
    return (int32_t)v >> (n >= 32 ? 31 : n);
}

static u32 load8(u32 a) {
    if (a >= sizeof mem) fail(5);
    return mem[a];
}

static void store8(u32 a, u32 v) {
    if (a >= sizeof mem) fail(6);
    mem[a] = v;
}

static u32 load(u32 a) {
    if (a > sizeof mem - 4) fail(7);
    return ((u32)mem[a] << 24) | ((u32)mem[a+1] << 16) |
           ((u32)mem[a+2] << 8) | mem[a+3];
}

static void store(u32 a, u32 v) {
    if (a > sizeof mem - 4) fail(8);
    mem[a] = v >> 24;
    mem[a+1] = v >> 16;
    mem[a+2] = v >> 8;
    mem[a+3] = v;
}

static void divide_signed(void) {
    int64_t n = (int32_t)r1, d = (int32_t)r0;
    if (!d) fail(9);
    r0 = n / d;
    r1 = n % d;
}
