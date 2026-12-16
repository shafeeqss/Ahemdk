#pragma once
#include <string>
#include <optional>
#include <unordered_map>
#include <chrono>

namespace otp::core {

enum class ResponseStatus {
    SUCCESS,
    ALREADY_SENT,
    RATE_LIMITED,
    INVALID_NUMBER,
    GEO_BLOCKED,
    VOIP_REJECTED,
    CAPTCHA,
    BROKEN,
    API_ERROR,
    UNKNOWN
};

struct ProbeRecord {
    std::string service;
    std::string url;
    ResponseStatus status;
    int http_code;
    std::string response_body;
    std::string error_message;
    std::chrono::system_clock::time_point timestamp;
    std::chrono::milliseconds duration_ms;
};

// Parse HTTP response to determine status
ResponseStatus parse_response(const std::string& body, int http_code, 
                             const std::unordered_map<std::string, std::string>& headers);

// Extract error message from response body
std::optional<std::string> extract_error(const std::string& body);

// Check if response indicates rate limiting
bool is_rate_limited(const std::string& body, int http_code);

} // namespace otp::core
