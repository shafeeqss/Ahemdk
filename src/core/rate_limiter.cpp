#include "core/rate_limiter.hpp"
#include <algorithm>
#include <random>
#include <vector>

namespace otp::core {

RateLimiter::RateLimiter() {}

std::optional<std::chrono::milliseconds> RateLimiter::should_allow(
    const std::string& phone,
    const std::string& ip
) {
    auto& state = states_[phone];
    state.phone = phone;
    state.ip = ip;
    
    // Clean old entries
    auto now = std::chrono::system_clock::now();
    auto one_min_ago = now - std::chrono::minutes(1);
    state.timestamps.erase(
        std::remove_if(state.timestamps.begin(), state.timestamps.end(),
            [one_min_ago](auto t) { return t < one_min_ago; }),
        state.timestamps.end()
    );
    
    // Check per-phone limit
    if (state.timestamps.size() >= state.per_phone_per_minute) {
        return std::chrono::minutes(1); // Wait 1 minute
    }
    
    // Check per-IP limit
    auto& ip_state = states_[ip];
    ip_state.ip = ip;
    auto ip_one_min_ago = now - std::chrono::minutes(1);
    ip_state.timestamps.erase(
        std::remove_if(ip_state.timestamps.begin(), ip_state.timestamps.end(),
            [ip_one_min_ago](auto t) { return t < ip_one_min_ago; }),
        ip_state.timestamps.end()
    );
    if (ip_state.timestamps.size() >= ip_state.per_ip_per_minute) {
        return std::chrono::minutes(1);
    }
    
    return std::nullopt; // Allowed
}

void RateLimiter::record_request(const std::string& phone, const std::string& ip) {
    auto now = std::chrono::system_clock::now();
    states_[phone].timestamps.push_back(now);
    states_[ip].timestamps.push_back(now);
}

std::chrono::milliseconds RateLimiter::backoff_delay(int retries) {
    // Exponential backoff with jitter
    std::random_device rd;
    std::mt19937 gen(rd());
    // Jitter is 10% of base, capped at 500ms
    // Clamp retries to 30 to avoid undefined shift on 32-bit int
    int safe_retries = std::min(retries, 30);
    auto base = static_cast<long>(1000 * (1LL << safe_retries)); // 2^retries ms
    std::uniform_int_distribution<int> jitter(1, std::min(base / 10, 500L));
    auto ms = base + jitter(gen);
    return std::chrono::milliseconds(std::min(ms, static_cast<long>(60000))); // Cap at 1 min
}

RateLimitState RateLimiter::get_state(const std::string& phone) const {
    auto it = states_.find(phone);
    if (it != states_.end()) return it->second;
    return RateLimitState{};
}

void RateLimiter::cleanup() {
    auto now = std::chrono::system_clock::now();
    auto one_min_ago = now - std::chrono::minutes(1);
    for (auto& [key, state] : states_) {
        state.timestamps.erase(
            std::remove_if(state.timestamps.begin(), state.timestamps.end(),
                [one_min_ago](auto t) { return t < one_min_ago; }),
            state.timestamps.end()
        );
    }
}

} // namespace otp::core
