// A bounded interpreter for the big-endian ARM integer subset used by the
// recognized score image. No guest system calls, JIT, file access or devices.
typedef unsigned int U;
typedef unsigned char B;
typedef signed int I;
_Static_assert(sizeof(U) == 4, "Requires 32-bit words");

static inline U load(B *p) {
    return ((U)p[0] << 24) | (p[1] << 16) | (p[2] << 8) | p[3];
}
static inline void store(B *p, U x) {
    p[0] = x >> 24; p[1] = x >> 16; p[2] = x >> 8; p[3] = x;
}
static inline U ror(U x, U n) {
    return (x >> (n & 31)) | (x << ((32-n) & 31));
}
static inline int condition(U code, U n, U z, U c, U v) {
    switch (code) {
        case 0: return z;
        case 1: return !z;
        case 2: return c;
        case 3: return !c;
        case 4: return n;
        case 5: return !n;
        case 6: return v;
        case 7: return !v;
        case 8: return c && !z;
        case 9: return !c || z;
        case 10: return n == v;
        case 11: return n != v;
        case 12: return !z && n == v;
        case 13: return z || n != v;
        case 14: return 1;
        default: return 0;
    }
}
static inline U shift(U x, U mode, U amount, int reg, U *carry) {
    if (!amount && reg) return x;
    switch (mode) {
        case 0:
            if (!amount) return x;
            *carry = amount > 32 ? 0 : (x >> (32-amount)) & 1;
            return amount >= 32 ? 0 : x << amount;
        case 1:
            if (!amount) amount = 32;
            *carry = amount > 32 ? 0 : (x >> (amount-1)) & 1;
            return amount >= 32 ? 0 : x >> amount;
        case 2:
            if (!amount || amount > 32) amount = 32;
            *carry = (x >> (amount-1)) & 1;
            return (I)x >> (amount == 32 ? 31 : amount);
        default:
            if (!amount) {
                U out = (x >> 1) | (*carry << 31);
                *carry = x & 1;
                return out;
            }
            x = ror(x, amount);
            *carry = x >> 31;
            return x;
    }
}

// r[15] holds the current instruction address between runs. r[16] packs NZCV.
// Read or write only within a private 1 MiB buffer. Stop before the caller's
// sentinel. Yield to Python every budget instructions for cancellation.
int execute(B *mem, U *r, U end, U budget) {
    U n = r[16] >> 3, z = (r[16] >> 2)&1, c = (r[16] >> 1)&1, v = r[16]&1;
    U pc = r[15];
    while (pc != end && budget--) {
        if ((pc & 3) || pc >= 0x522f8) return -1;
        U op = load(mem+pc);
        r[15] = pc+8;
        pc += 4;
        if ((op>>28) != 14 && !condition(op>>28,n,z,c,v)) continue;
        U group = (op>>25)&7, rd = (op>>12)&15, rn = (op>>16)&15;
        U a = r[rn], b = r[op&15], flag = op & (1<<20);
        U pre = (op>>24)&1, up = (op>>23)&1;
        if (group == 5) {
            if (pre) r[14] = pc;
            pc += 4 + ((I)(op << 8) >> 6);
            continue;
        }
        if (group == 4) {
            U mask = op&65535;
            if (!mask || op&(1<<22)) return -2;
            U size = __builtin_popcount(mask)*4;
            U addr = (up ? a : a-size) + (pre == up ? 4 : 0);
            if (addr > 0x100000-size || (addr&3)) return -3;
            for (U bits=mask; bits; bits &= bits-1, addr+=4) {
                U i = __builtin_ctz(bits);
                if (flag) r[i] = load(mem+addr);
                else store(mem+addr, i==15 ? pc+8 : r[i]);
            }
            if (op&(1<<21)) r[rn] = up ? a+size : a-size;
            if (flag && (mask & 32768)) pc = r[15];
            continue;
        }
        if (group > 5) return -4;
        U carry = c;
        if (group == 2 || group == 3) {
            U offset = group == 2 ? (op&4095) : shift(b,(op>>5)&3,(op>>7)&31,0,&carry);
            U next = up ? a+offset : a-offset;
            U addr = pre ? next : a;
            if (addr >= 0x100000) return -5;
            if (op&(1<<22)) {
                if (flag) r[rd] = mem[addr];
                else mem[addr] = r[rd];
            } else {
                if (flag) r[rd] = ror(load(mem+(addr&~3u)),8*(addr&3));
                else store(mem+(addr&~3u), r[rd]);
            }
            if (!pre || op&(1<<21)) r[rn] = next;
            if (flag && rd==15) pc = r[15];
            continue;
        }
        if ((op&0x0fc000f0) == 0x90) {
            U x = b*r[(op>>8)&15];
            if (op&(1<<21)) x += r[rd];
            r[rn] = x;
            if (flag) { n = x>>31; z = !x; }
            continue;
        }
        if (group == 1) {
            U rot = (op>>7)&30;
            b = ror(op&255,rot);
            if (rot) carry = b>>31;
        } else {
            if ((op&0x90) == 0x90) return -6;
            int reg = op & 16;
            U amount = reg ? (r[(op>>8)&15]&255) : ((op>>7)&31);
            b = shift(b,(op>>5)&3,amount,reg,&carry);
        }
        U kind = (op>>21)&15, x, overflow=v;
        switch (kind) {
            case 0: case 8: x=a&b; break;
            case 1: case 9: x=a^b; break;
            case 12: x=a|b; break;
            case 13: x=b; break;
            case 14: x=a&~b; break;
            case 15: x=~b; break;
            default: {
                if (kind==3 || kind==7) { U tmp=a; a=b; b=tmp; }
                int sub = kind!=4 && kind!=5 && kind!=11;
                if (sub) b=~b;
                U add = kind>=5 && kind<=7 ? c : (U)sub;
                unsigned long long sum = (unsigned long long)a + b + add;
                x = (U)sum;
                carry = sum>>32;
                overflow = (~(a^b) & (a^x))>>31;
            }
        }
        if (flag) { n=x>>31; z=!x; c=carry; v=overflow; }
        if (kind<8 || kind>=12) {
            r[rd]=x;
            if (rd==15) pc=x;
        }
    }
    r[15]=pc;
    r[16]=(n<<3)|(z<<2)|(c<<1)|v;
    return pc==end;
}
