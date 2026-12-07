#include "verstaerker.h"

namespace kz {

uint32_t Verstaerker::beginne(uint32_t) {
    spielt_ = true;
    if (an_) return 0;
    an_ = true;
    return VORLAUF_MS;
}

void Verstaerker::ende(uint32_t jetzt) {
    spielt_ = false;
    ende_ = jetzt;
}

bool Verstaerker::abschalten(uint32_t jetzt) {
    if (!an_ || spielt_ || jetzt - ende_ < NACHLAUF_MS) return false;
    an_ = false;
    return true;
}

void Verstaerker::sofort_aus() {
    an_ = false;
    spielt_ = false;
}

}  // namespace kz
