#pragma once
#include <cstdint>

namespace Rose {
enum class Pressure { Normal, Low, Critical };

// Enter at 20% / 10%, recover three percentage points higher. A missing
// sample must never cause an unload. Use KiB throughout, as in /proc/meminfo.
constexpr Pressure pressure(Pressure previous, std::int64_t available, std::int64_t total) {
    if (total <= 0 || available < 0 || available > total) return Pressure::Normal;
    const double percent = 100.0 * available / total;
    if (percent <= 10 || (previous == Pressure::Critical && percent < 13))
        return Pressure::Critical;
    if (percent <= 20 || (previous != Pressure::Normal && percent < 23))
        return Pressure::Low;
    return Pressure::Normal;
}

constexpr int adaptiveLimit(Pressure level) {
    return level == Pressure::Critical ? 5 : level == Pressure::Low ? 15 : 0;
}

constexpr int minutes(Pressure level, int native) {
    if (native <= 0) return 0;
    const int limit = adaptiveLimit(level);
    return !limit || native < limit ? native : limit;
}
}
