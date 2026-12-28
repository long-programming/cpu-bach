/* One context per movement. The caller owns both buffers. No shared
   mutable state, guest code, file access or process termination. */
#include <stdint.h>
typedef uint32_t u32;
#define API __attribute__((visibility("default")))
enum { WORKSPACE_BYTES = 0x100000, CANCELLED = 20, LIMIT_REACHED = 21 };
typedef struct {
    unsigned char *memory;
    const u32 *stop;
    u32 ticks;
    int error;
} Composer;

API void partita_cancel(u32 *stop) {
    __atomic_store_n(stop, 1u, __ATOMIC_RELEASE);
}

/* Check each loop and entry for errors. Amortize atomic reads across
   1024 checkpoints. An independent ceiling guards unproductive loops. */
static inline int stopped(Composer *ctx) {
    if (ctx->error) return 1;
    if (++ctx->ticks == 0) ctx->error = LIMIT_REACHED;
    else if (!(ctx->ticks & 1023u) && __atomic_load_n(ctx->stop, __ATOMIC_ACQUIRE))
        ctx->error = CANCELLED;
    return ctx->error != 0;
}
