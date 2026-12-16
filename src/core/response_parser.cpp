#include "core/response_parser.hpp"
#include <algorithm>
#include <regex>
#include <unordered_map>
#include <vector>

namespace otp::core {

ResponseStatus parse_response(const std::string& body, int http_code,
                               const std::unordered_map<std::string, std::string>& headers) {
    // Check body-based status indicators before HTTP status (body text takes priority)
    std::string lower = body;
    std::transform(lower.begin(), lower.end(), lower.begin(), ::tolower);

    // Check for already sent (duplicate OTP already in progress)
    if (lower.find("already sent") != std::string::npos ||
        lower.find("already been sent") != std::string::npos ||
        lower.find("otp already sent") != std::string::npos ||
        lower.find("verification code already sent") != std::string::npos ||
        lower.find("code already sent") != std::string::npos) {
        return ResponseStatus::ALREADY_SENT;
    }

    // Check for geo blocked
    if (lower.find("geo blocked") != std::string::npos ||
        lower.find("geoblock") != std::string::npos ||
        lower.find("geoblocked") != std::string::npos ||
        lower.find("not available in your country") != std::string::npos ||
        lower.find("country not supported") != std::string::npos ||
        lower.find("region not supported") != std::string::npos ||
        lower.find("not available in") != std::string::npos ||
        lower.find("service not available") != std::string::npos) {
        return ResponseStatus::GEO_BLOCKED;
    }

    // Check for VOIP rejected
    if (lower.find("voip") != std::string::npos ||
        lower.find("virtual number") != std::string::npos ||
        lower.find("mobile voip") != std::string::npos ||
        lower.find("non-mobile") != std::string::npos ||
        lower.find("landline") != std::string::npos ||
        lower.find("toll free") != std::string::npos ||
        lower.find("tollfree") != std::string::npos ||
        lower.find("premium rate") != std::string::npos ||
        lower.find("premium_rate") != std::string::npos) {
        return ResponseStatus::VOIP_REJECTED;
    }

    // Check for captcha
    if (lower.find("captcha") != std::string::npos ||
        lower.find("recaptcha") != std::string::npos ||
        lower.find("re-captcha") != std::string::npos ||
        lower.find("verify you are human") != std::string::npos ||
        lower.find("verify you are not") != std::string::npos ||
        lower.find("prove you are not") != std::string::npos ||
        lower.find("bot") != std::string::npos) {
        return ResponseStatus::CAPTCHA;
    }

    // Check for broken service
    if (lower.find("service unavailable") != std::string::npos ||
        lower.find("service is down") != std::string::npos ||
        lower.find("service is broken") != std::string::npos) {
        return ResponseStatus::BROKEN;
    }

    // Check for invalid number
    std::regex invalid_num_regex(R"(invalid.*phone|invalid.*number|invalid.*mobile)",
                                 std::regex::icase);
    if (std::regex_search(body, invalid_num_regex)) {
        return ResponseStatus::INVALID_NUMBER;
    }

    // Check headers for rate limit info
    auto it = headers.find("X-RateLimit-Remaining");
    if (it != headers.end() && it->second == "0") {
        return ResponseStatus::RATE_LIMITED;
    }

    // Check body for rate limit indicators
    if (is_rate_limited(body, http_code)) {
        return ResponseStatus::RATE_LIMITED;
    }

    // HTTP 429 = rate limited
    if (http_code == 429) {
        return ResponseStatus::RATE_LIMITED;
    }

    // HTTP 200-299 = check body for success patterns
    if (http_code >= 200 && http_code < 300) {
        // Body-based success indicators
        if (lower.find("ok") != std::string::npos ||
            lower.find("success") != std::string::npos ||
            lower.find("verified") != std::string::npos ||
            lower.find("sent") != std::string::npos ||
            lower.find("confirmed") != std::string::npos ||
            lower.find("complete") != std::string::npos) {
            return ResponseStatus::SUCCESS;
        }
        // No success pattern found in body — unknown
        return ResponseStatus::UNKNOWN;
    }

    // HTTP 400-499 = API error
    if (http_code >= 400 && http_code < 500) {
        return ResponseStatus::API_ERROR;
    }

    // HTTP 500-599 = server error
    if (http_code >= 500) {
        return ResponseStatus::API_ERROR;
    }

    return ResponseStatus::UNKNOWN;
}

std::optional<std::string> extract_error(const std::string& body) {
    // Try common error fields
    std::vector<std::string> error_fields = {
        "error", "message", "error_message", "errorDescription",
        "errorMessage", "errorDetail", "errorDescription", "error_msg"
    };

    for (const auto& field : error_fields) {
        std::string pattern = "\"" + field + "\"";
        auto pos = body.find(pattern);
        if (pos != std::string::npos) {
            auto start = body.find('"', pos + pattern.length());
            auto end = body.find('"', start + 1);
            if (start != std::string::npos && end != std::string::npos) {
                return body.substr(start + 1, end - start - 1);
            }
        }
    }
    return std::nullopt;
}

bool is_rate_limited(const std::string& body, int http_code) {
    // Check for rate limit indicators in body
    std::vector<std::string> indicators = {
        "rate limit", "too many requests", "too many",
        "request limit", "limit reached", "exceeded",
        "retry", "try again", "please wait"
    };

    std::string lower = body;
    std::transform(lower.begin(), lower.end(), lower.begin(), ::tolower);

    for (const auto& indicator : indicators) {
        if (lower.find(indicator) != std::string::npos) {
            return true;
        }
    }

    return false;
}

} // namespace otp::core
