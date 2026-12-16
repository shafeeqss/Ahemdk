#pragma once
#include <string>
#include <unordered_map>
#include <vector>
#include <chrono>
#include <optional>

namespace otp::core {

struct RateLimitState {
    std::string phone;
    std::string ip;
    std::vector<std::chrono::system_clock::time_point> timestamps;
    int per_phone_per_minute = 10;
    int per_ip_per_minute = 20;
    bool exponential_backoff = true;
    std::chrono::milliseconds backoff_base{1000};
    int retry_count = 0;
};

class RateLimiter {
public:
    RateLimiter();
    
    // Check if a request should be allowed
    std::optional<std::chrono::milliseconds> should_allow(
        const std::string& phone,
        const std::string& ip
    );
    
    // Record a request
    void record_request(const std::string& phone, const std::string& ip);
    
    // Apply exponential backoff delay
    std::chrono::milliseconds backoff_delay(int retries);
    
    // Get current state for a phone
    RateLimitState get_state(const std::string& phone) const;
    
    // Clean old entries (older than 1 minute)
    void cleanup();

private:
    std::unordered_map<std::string, RateLimitState> states_;
    
    bool is_within_limit(const RateLimitState& state, int limit);
};

} // namespace otp::core
