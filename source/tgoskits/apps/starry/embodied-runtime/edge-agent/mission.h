#ifndef EMBODIED_EDGE_MISSION_H
#define EMBODIED_EDGE_MISSION_H

#include <stdbool.h>

enum mission_phase {
    MISSION_BEGIN = 1,
    MISSION_DISPATCH,
    MISSION_FEEDBACK,
    MISSION_FINISH,
};

enum mission_outcome {
    MISSION_SUCCEEDED = 1,
    MISSION_FAILED,
    MISSION_STOPPED,
    MISSION_INTERRUPTED,
};

struct edge_mission {
    char task[33];
    char subject[81];
    char destination[81];
    char physical_operation[81];
    int pending_physical;
    int last_physical;
    int last_outcome;
    bool uncertain;
    bool closed;
};

const char *mission_step(struct edge_mission *mission, const char *task, int phase,
                          int token, int outcome, bool physical, const char *subject,
                          const char *destination, const char *operation);

#endif
