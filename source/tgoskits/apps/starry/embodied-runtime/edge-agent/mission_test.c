#include "mission.h"

#include <assert.h>
#include <string.h>

static void check(struct edge_mission *mission, const char *id, int phase,
                  int token, int outcome, bool physical, const char *expected)
{
    assert(strcmp(mission_step(mission, id, phase, token, outcome, physical,
                               "tote-large-smoke", "pallet-slot-a", "arm.follow"), expected) == 0);
}

int main(void)
{
    struct edge_mission mission = {0};
    check(&mission, "pick", MISSION_DISPATCH, 1, 0, true, "mission_unknown");
    check(&mission, "pick", MISSION_BEGIN, 0, 0, false, "mission_ready");
    assert(strcmp(mission_step(&mission, "pick", MISSION_DISPATCH, 1, 0, true,
                               "different-tote", "pallet-slot-a", "arm.follow"),
                  "mission_mismatch") == 0);
    check(&mission, "pick", MISSION_DISPATCH, 1, 0, true, "mission_dispatch");
    check(&mission, "pick", MISSION_DISPATCH, 2, 0, false, "mission_dispatch");
    check(&mission, "pick", MISSION_DISPATCH, 3, 0, true, "mission_wait");
    check(&mission, "pick", MISSION_FINISH, 0, MISSION_SUCCEEDED, false, "mission_wait");
    check(&mission, "pick", MISSION_FEEDBACK, 3, MISSION_SUCCEEDED, true, "mission_mismatch");
    check(&mission, "pick", MISSION_FEEDBACK, 1, MISSION_FAILED, true, "mission_recover");
    check(&mission, "pick", MISSION_DISPATCH, 3, 0, true, "mission_dispatch");
    check(&mission, "pick", MISSION_FEEDBACK, 3, MISSION_INTERRUPTED, true, "mission_halt");
    check(&mission, "pick", MISSION_DISPATCH, 4, 0, true, "mission_halt");
    check(&mission, "pick", MISSION_BEGIN, 0, 0, false, "mission_halt");

    check(&mission, "place", MISSION_BEGIN, 0, 0, false, "mission_ready");
    check(&mission, "place", MISSION_DISPATCH, 4, 0, true, "mission_dispatch");
    check(&mission, "pick", MISSION_FEEDBACK, 4, MISSION_SUCCEEDED, true, "mission_unknown");
    check(&mission, "place", MISSION_FEEDBACK, 4, MISSION_SUCCEEDED, true, "mission_observed");
    check(&mission, "place", MISSION_FEEDBACK, 4, MISSION_SUCCEEDED, true, "mission_observed");
    check(&mission, "place", MISSION_FINISH, 0, MISSION_SUCCEEDED, false, "mission_complete");
    check(&mission, "place", MISSION_DISPATCH, 5, 0, true, "mission_closed");
}
