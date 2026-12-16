#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include "core/response_parser.hpp"

namespace otp::cli {

// Human-readable name for a ResponseStatus enum value.
std::string status_name(core::ResponseStatus s);

// Formats output for different display modes
class OutputFormatter {
public:
    // Format probe results as text
    static std::string format_text(const std::vector<std::string>& lines);
    
    // Format probe results as JSON
    static std::string format_json(const std::vector<std::string>& lines);
    
    // Format probe results as table
    static std::string format_table(const std::vector<std::string>& lines);
};

} // namespace otp::cli
