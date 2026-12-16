#pragma once
#include <string>
#include <unordered_map>

namespace otp::detect {

// Analyzes browser fingerprint for bot detection
struct FingerprintData {
    std::string canvas_hash;
    std::string audio_hash;
    std::string webgl_hash;
    std::string screen_resolution;
    std::string timezone;
    std::string language;
    std::string user_agent;
    std::string platform;
    std::string vendor;
};

// Computes a fingerprint hash
std::string compute_fingerprint(const FingerprintData& data);

// Checks if fingerprint matches known bot patterns
bool is_bot_fingerprint(const FingerprintData& data);

// IP reputation check
struct IpReputation {
    std::string ip;
    bool is_proxy;
    bool is_datacenter;
    bool is_residential;
    int reputation_score;
    std::string country;
};

// Gets IP reputation (offline default)
IpReputation get_ip_reputation(const std::string& ip);

} // namespace otp::detect
