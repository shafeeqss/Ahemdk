#include "cli/output.hpp"
#include <sstream>
#include <iomanip>
#include <algorithm>
#include "core/response_parser.hpp"

namespace otp::cli {

std::string status_name(core::ResponseStatus s) {
    switch (s) {
        case core::ResponseStatus::SUCCESS:        return "success";
        case core::ResponseStatus::ALREADY_SENT:   return "already_sent";
        case core::ResponseStatus::RATE_LIMITED:   return "rate_limited";
        case core::ResponseStatus::VOIP_REJECTED:  return "voip_rejected";
        case core::ResponseStatus::CAPTCHA:        return "captcha";
        case core::ResponseStatus::BROKEN:         return "broken";
        case core::ResponseStatus::API_ERROR:      return "api_error";
        case core::ResponseStatus::INVALID_NUMBER: return "invalid";
        default:                                   return "unknown";
    }
}

std::string OutputFormatter::format_text(const std::vector<std::string>& lines) {
    std::ostringstream ss;
    for (const auto& line : lines) {
        ss << line << "\n";
    }
    return ss.str();
}

std::string OutputFormatter::format_json(const std::vector<std::string>& lines) {
    std::ostringstream ss;
    ss << "[\n";
    for (size_t i = 0; i < lines.size(); ++i) {
        ss << "  \"" << lines[i] << "\"" << (i + 1 < lines.size() ? "," : "") << "\n";
    }
    ss << "]\n";
    return ss.str();
}

std::string OutputFormatter::format_table(const std::vector<std::string>& lines) {
    std::ostringstream ss;
    // Simple table format
    ss << "+------------------+------------------+\n";
    ss << "| Service          | Status           |\n";
    ss << "+------------------+------------------+\n";
    for (const auto& line : lines) {
        ss << "| " << line << "|\n";
    }
    ss << "+------------------+------------------+\n";
    return ss.str();
}

} // namespace otp::cli
