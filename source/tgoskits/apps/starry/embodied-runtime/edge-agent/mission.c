#include "mission.h"

#include <string.h>

const char *mission_step(struct edge_mission *mission, const char *task, int phase,
                          int token, int outcome, bool physical, const char *subject,
                          const char *destination, const char *operation)
{
    bool same_task = strcmp(task, mission->task) == 0;
    if (same_task && (strcmp(subject, mission->subject) != 0 ||
                      strcmp(destination, mission->destination) != 0))
        return "mission_mismatch";
    if (phase == MISSION_BEGIN && token == 0 && outcome == 0 && !physical) {
        if (!same_task) {
            *mission = (struct edge_mission){0};
            strcpy(mission->task, task);
            strcpy(mission->subject, subject);
            strcpy(mission->destination, destination);
        }
        if (mission->uncertain)
            return "mission_halt";
        return mission->closed ? "mission_closed" : "mission_ready";
    }
    if (!same_task)
        return "mission_unknown";
    if (mission->closed)
        return "mission_closed";
    if (mission->uncertain)
        return "mission_halt";
    if (phase == MISSION_DISPATCH && token > 0 && outcome == 0) {
        if (physical && mission->pending_physical) {
            return mission->pending_physical == token &&
                   strcmp(operation, mission->physical_operation) == 0 ? "mission_dispatch" : "mission_wait";
        }
        if (physical) {
            mission->pending_physical = token;
            strcpy(mission->physical_operation, operation);
        }
        return "mission_dispatch";
    }
    if (outcome < MISSION_SUCCEEDED || outcome > MISSION_INTERRUPTED)
        return "rejected_arguments";
    if (phase == MISSION_FEEDBACK && token > 0) {
        if (physical) {
            if (strcmp(operation, mission->physical_operation) != 0)
                return "mission_mismatch";
            if (mission->pending_physical == token) {
                mission->pending_physical = 0;
                mission->last_physical = token;
                mission->last_outcome = outcome;
                mission->uncertain = outcome == MISSION_INTERRUPTED;
            } else if (mission->last_physical != token || mission->last_outcome != outcome) {
                return "mission_mismatch";
            }
        }
        if (mission->uncertain)
            return "mission_halt";
        return outcome == MISSION_SUCCEEDED ? "mission_observed" : "mission_recover";
    }
    if (phase == MISSION_FINISH && token == 0 && !physical) {
        if (mission->pending_physical)
            return "mission_wait";
        mission->closed = true;
        return outcome == MISSION_SUCCEEDED ? "mission_complete" : "mission_ended";
    }
    return "rejected_arguments";
}
