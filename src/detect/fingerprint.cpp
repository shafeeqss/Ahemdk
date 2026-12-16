#include "detect/fingerprint.hpp"
#include <sstream>
#include <algorithm>
#include <iostream>
#include <vector>

namespace otp::detect {

std::string compute_fingerprint(const FingerprintData& data) {
    std::ostringstream ss;
    ss << data.canvas_hash << data.audio_hash << data.webgl_hash
       << data.screen_resolution << data.timezone << data.language
       << data.user_agent << data.platform << data.vendor;
    
    // Simple hash
    unsigned long hash = 5381;
    for (char c : ss.str()) {
        hash = ((hash << 5) + hash) + c;
    }
    
    std::ostringstream hex;
    hex << std::hex << hash;
    return hex.str();
}

bool is_bot_fingerprint(const FingerprintData& data) {
    // Known bot patterns
    static const std::vector<std::string> bot_indicators = {
        "headless", "phantom", "puppeteer", "selenium", "webdriver"
    };
    
    std::string lower = data.user_agent;
    std::transform(lower.begin(), lower.end(), lower.begin(), ::tolower);
    
    for (const auto& indicator : bot_indicators) {
        if (lower.find(indicator) != std::string::npos) {
            return true;
        }
    }
    
    return false;
}

IpReputation get_ip_reputation(const std::string& ip) {
    // Deterministic default for offline use
    IpReputation reputation;
    reputation.ip = ip;
    reputation.is_proxy = false;
    reputation.is_datacenter = false;
    reputation.is_residential = true;
    reputation.reputation_score = 80;
    reputation.country = "US";
    return reputation;
}

} // namespace otp::detect
