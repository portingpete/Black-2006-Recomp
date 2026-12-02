#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>

typedef uint32_t DWORD;
typedef struct { int64_t QuadPart; } LARGE_INTEGER;
static int64_t now = 1000000;
static int QueryPerformanceFrequency(LARGE_INTEGER *f) { f->QuadPart = 1000000; return 1; }
static void QueryPerformanceCounter(LARGE_INTEGER *t) { t->QuadPart = now; }
static void Sleep(DWORD ms) { now += 1000 * (int64_t)ms; }

static uint32_t memory[0x300000 / 4];
#define GUEST32(address) memory[(address) / 4u]
#define GUEST8(address) (((unsigned char *)memory)[(address)])
static int black_pc_ram_span(uint32_t address, uint32_t length)
{
    return address != 0 && address <= sizeof(memory) - length;
}
static unsigned black_hz = 120;
static int black_step_halved = 1;
static unsigned black_sim_hz(void) { return black_step_halved ? black_hz : 30u; }
#include "../../src/black_frame_pacing.inc"

static const uint32_t main_object = 0x10000, core = 0x40000, camera = 0x50000;
static int tick(void)
{
    ++GUEST32(0x2F4368u);
    return black_simulation_only_tick(main_object, 0x20BBC0u);
}

int main(void)
{
    GUEST32(0x2D45D4u) = core;
    GUEST32(0x2D12B8u) = camera;
    GUEST32(core + 0x5AE0u) = 28;
    GUEST8(core + 0x28u) = 1;
    const unsigned rates[] = {30, 60, 120, 240};
    for (unsigned mode = 0; mode < 4; ++mode) {
        black_hz = rates[mode];
        now += 1000000;
        assert(!tick());
        const int64_t start = now;
        unsigned renders = 0, updates = 0, skipped = 0;
        while (now - start < 3000000) {
            ++updates;
            if (tick()) {
                assert(++skipped <= 7);
            } else {
                skipped = 0;
                ++renders;
                /* Alternate between a slow frame, a fast one and a hitch. */
                now += renders % 3 == 0 ? 52000 : renders % 2 == 0 ? 3000 : 22000;
            }
        }
        /* Finish on the target cadence so the final long render has a chance
         * to pay its outstanding steps before measuring elapsed time. */
        const int64_t settle = now + 250000;
        while (now < settle) {
            ++updates;
            if (!tick()) now += 1000000 / black_hz;
        }
        const int64_t expected = (now - start) * black_hz / 1000000;
        printf("%u Hz: %u updates, %u frames, expected %lld ticks\n", black_hz, updates, renders, (long long)expected);
        fflush(stdout);
        assert(llabs((int64_t)updates - expected) <= 2);
    }

    /* A pause, a scripted camera, and a discontinuous native tick each
     * discard stale time. The first gameplay frame after them is visible. */
    now += 40000;
    GUEST8(core + 0x28u) = 0;
    assert(!tick());
    GUEST8(core + 0x28u) = 1;
    assert(!tick());
    now += 40000;
    GUEST8(camera + 0x821u) = 1;
    assert(!tick());
    GUEST8(camera + 0x821u) = 0;
    assert(!tick());
    now += 40000;
    GUEST32(0x2F4368u) += 10;
    assert(!tick());
    now += 5000000;
    assert(!tick());

    /* A requested faster mode can leave the retail 30 Hz step in force. */
    black_hz = 120;
    black_step_halved = 0;
    GUEST32(0x2F3A38u) = 0x3D088889u;
    now += 1000000;
    assert(!tick());
    now += 50000;
    assert(!tick());
    return 0;
}
