/* Add-on asset IDs never enter the retail eight-entry campaign tables. The
 * frontend selects a save namespace before the memory-card/profile screen. */
#include <stddef.h>

typedef struct BlackWaypoint {
    char objective[96];
    float x, y, z, radius;
} BlackWaypoint;
typedef struct BlackCampaign {
    char magic[4];
    uint32_t count;
    char title[48];
    BlackWaypoint points[16];
} BlackCampaign;
static BlackCampaign black_campaign;
static int campaign_selected, campaign_picker, campaign_active, campaign_loaded;
static unsigned campaign_point;
static uint32_t campaign_guest_text;
/* Title, first briefing objective and the second briefing line. */
static const char campaign_help[] = "Pause to check your route and finish at extraction.";
static int campaign_distance, campaign_completed;
static char campaign_result_path[80];

static int campaign_text_valid(const char *s, size_t cap)
{
    size_t i;
    for (i = 0; i < cap; ++i) {
        if (!s[i]) return i != 0;
        if ((unsigned char)s[i] < 32 || (unsigned char)s[i] > 126 || s[i] == '%') return 0;
    }
    return 0;
}

static void campaign_read(void)
{
    FILE *f = fopen("game/campaigns/level_09/campaign.bin", "rb");
    BlackCampaign c = {0};
    unsigned i;
    if (!f) return;
    if (fread(&c, 1, offsetof(BlackCampaign, points), f) != offsetof(BlackCampaign, points) ||
        memcmp(c.magic, "BCM1", 4) || !c.count || c.count > 16 ||
        !campaign_text_valid(c.title, sizeof(c.title)) ||
        fread(c.points, sizeof(c.points[0]), c.count, f) != c.count || fgetc(f) != EOF) goto done;
    for (i = 0; i < c.count; ++i) {
        const BlackWaypoint *p = &c.points[i];
        if (!campaign_text_valid(p->objective, sizeof(p->objective)) ||
            !isfinite(p->x) || !isfinite(p->y) || !isfinite(p->z) ||
            !(p->radius >= 0.1f && p->radius <= 100.0f)) goto done;
    }
    /* Key the completion mark to the installed route, since a different
     * author's package may occupy the same bonus slot later. */
    uint64_t id = 0xCBF29CE484222325ull;
    const unsigned char *bytes = (const unsigned char *)&c;
    const size_t size = offsetof(BlackCampaign, points) + sizeof(c.points[0]) * c.count;
    for (size_t j = 0; j < size; ++j) id = (id ^ bytes[j]) * 0x100000001B3ull;
    snprintf(campaign_result_path, sizeof(campaign_result_path), "save/level_09/complete-%016llx", (unsigned long long)id);
    campaign_completed = GetFileAttributesA(campaign_result_path) != INVALID_FILE_ATTRIBUTES;
    black_campaign = c;
done:
    fclose(f);
}

extern void xbox_path_init(const char *game_dir, const char *save_dir);
static void campaign_choose(int custom)
{
    if (!campaign_picker || campaign_selected) return;
    campaign_selected = 1;
    if (custom && black_campaign.count) {
        if (!CreateDirectoryA("save/level_09", NULL) && GetLastError() != ERROR_ALREADY_EXISTS) {
            fprintf(stderr, "[CAMPAIGN] Could not open the custom save directory\n");
            campaign_selected = 0;
            return;
        }
        xbox_path_init("game/campaigns/level_09", "save/level_09");
        campaign_guest_text = xbox_HeapAlloc(48u + 96u + sizeof(campaign_help), 16);
        if (campaign_guest_text) {
            char *text = (char *)((uintptr_t)g_xbox_mem_offset + campaign_guest_text);
            memcpy(text, black_campaign.title, 48);
            memcpy(text + 48, black_campaign.points[0].objective, 96);
            memcpy(text + 144, campaign_help, sizeof(campaign_help));
        }
        campaign_active = 1;
        fprintf(stderr, "[CAMPAIGN] Selected level_09: %s\n", black_campaign.title);
    }
}

/* These retail sprintf formats all take the directory number as their first
 * vararg. Other numeric arguments identify the stage/unit and pass through. */
void black_campaign_asset_args(uint32_t sp)
{
    if (!campaign_active || !black_pc_ram_span(sp, 16)) return;
    switch (GUEST32(sp + 8)) {
    case 0x28F3C4: case 0x28F3F0: case 0x28F42C: case 0x28F458:
    case 0x28F480: case 0x28F49C: case 0x29073C: case 0x290758:
    case 0x290884: case 0x290C68: case 0x290C88: case 0x290D38:
    case 0x290D80: case 0x290DA4: case 0x290DD4: case 0x290E7C:
        GUEST32(sp + 12) = 9;
    }
}

/* Player one's update, after native collision and movement. */
static void campaign_visit(uint32_t core)
{
    float xyz[3];
    double dx, dy, dz, d;
    const BlackWaypoint *p;
    if (!campaign_loaded || campaign_point >= black_campaign.count) return;
    p = &black_campaign.points[campaign_point];
    memcpy(xyz, (const void *)((uintptr_t)g_xbox_mem_offset + core + 0xD0), sizeof(xyz));
    dx = (double)xyz[0] - p->x;
    dy = (double)xyz[1] - p->y;
    dz = (double)xyz[2] - p->z;
    d = sqrt(dx * dx + dy * dy + dz * dz);
    if (!(d >= 0 && d < 1000000)) return;
    campaign_distance = (int)(d + 0.5);
    if (d <= p->radius) {
        ++campaign_point;
        if (campaign_point == black_campaign.count && !campaign_completed) {
            HANDLE mark = CreateFileA(campaign_result_path, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                      NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
            if (mark != INVALID_HANDLE_VALUE) { CloseHandle(mark); campaign_completed = 1; }
            else fprintf(stderr, "[CAMPAIGN] Could not save route completion (%lu)\n", (unsigned long)GetLastError());
        }
        fprintf(stderr, "[CAMPAIGN] %s: reached waypoint %u/%u\n", black_campaign.title,
                campaign_point, black_campaign.count);
    }
}
