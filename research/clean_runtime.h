/* Private, disc-specific offline engine. Byte offsets identify shared score
   fields and temporary arrays. All word arithmetic wraps to 32 bits. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef uint32_t u32;
static unsigned char mem[0x100000];

static _Noreturn void fail(int reason) {
    exit(reason);
}

static u32 load8(u32 address) {
    if (address >= sizeof mem) fail(5);
    return mem[address];
}

static void store8(u32 address, u32 byte) {
    if (address >= sizeof mem) fail(6);
    mem[address] = byte;
}

static u32 load(u32 address) {
    if (address > sizeof mem - 4) fail(7);
    unsigned char *p = mem + address;
    return ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | p[3];
}

static void store(u32 address, u32 word) {
    if (address > sizeof mem - 4) fail(8);
    unsigned char *p = mem + address;
    p[0] = word >> 24;
    p[1] = word >> 16;
    p[2] = word >> 8;
    p[3] = word;
}

static u32 signed_byte(u32 x) { return (int8_t)x; }
static u32 shl(u32 value, u32 count) {
    count &= 255;
    return count >= 32 ? 0 : value << count;
}
static u32 sar(u32 value, u32 count) {
    count &= 255;
    return (int32_t)value >> (count >= 32 ? 31 : count);
}
static u32 quotient(u32 dividend, u32 divisor) {
    if (!divisor) fail(9);
    return (int64_t)(int32_t)dividend / (int32_t)divisor;
}
static u32 remainder_of(u32 dividend, u32 divisor) {
    if (!divisor) fail(9);
    return (int64_t)(int32_t)dividend % (int32_t)divisor;
}
static void check_callback(u32 id) {
    if (id != 0x233e4) fail(4);
}
