/* Called after the native input, world, sound and camera updates. The next
 * outer iteration performs another ordinary fixed step even if this one
 * omits drawing. QPC debt is measured in counter ticks multiplied by Hz,
 * keeping the fractional part of a step across presentation boundaries. */
int black_simulation_only_tick(uint32_t main, uint32_t draw)
{
    static LARGE_INTEGER frequency, previous;
    static int64_t debt;
    static uint32_t last_tick;
    static unsigned consecutive;
    LARGE_INTEGER now;
    const uint32_t tick = GUEST32(0x002F4368u);
    const uint32_t core = GUEST32(0x002D45D4u);
    const uint32_t camera = GUEST32(0x002D12B8u);
    const unsigned hz = black_sim_hz();
    /* 20BBC0 is the mission draw method. Frontend, transitions, scripted
     * cameras and stopped timers retain the title's ordinary presentation. */
    if (draw != 0x0020BBC0u || !black_pc_ram_span(core, 0x5AE4u) ||
        GUEST32(core + 0x5AE0u) != 0x1Cu || !GUEST8(core + 0x28u) ||
        GUEST8(main + 0x210C8u) || GUEST8(main + 0x210CCu) ||
        !black_pc_ram_span(camera, 0x822u) || GUEST8(camera + 0x821u) ||
        (!black_step_halved && GUEST32(0x002F3A38u) != 0x3D088889u)) {
        previous.QuadPart = 0;
        return 0;
    }
    if (!frequency.QuadPart && !QueryPerformanceFrequency(&frequency)) return 0;
    QueryPerformanceCounter(&now);
    const int64_t elapsed = now.QuadPart - previous.QuadPart;
    if (!previous.QuadPart || tick != last_tick + 1u || elapsed < 0 ||
        elapsed > frequency.QuadPart / 4) {
        debt = 0;
        consecutive = 0;
    } else {
        debt += elapsed * hz - frequency.QuadPart;
    }
    last_tick = tick;
    previous = now;
    /* Bound recovery work after stalls and present at least every eighth
     * update when the simulation itself is under sustained load. */
    const int64_t max_debt = frequency.QuadPart * hz / 4;
    if (debt > max_debt) debt = max_debt;
    if (debt >= frequency.QuadPart && consecutive < 7u) {
        ++consecutive;
        return 1;
    }
    consecutive = 0;
    if (debt < -frequency.QuadPart / 2) {
        const DWORD ms = (DWORD)(-debt * 1000 / ((int64_t)hz * frequency.QuadPart));
        if (ms) Sleep(ms);
    }
    return 0;
}
