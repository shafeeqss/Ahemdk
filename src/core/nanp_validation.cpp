#include "core/nanp_validation.hpp"
#include <algorithm>
#include <stdexcept>

namespace otp::core {

std::optional<std::string> validate_nanp(const std::string& input) {
    std::string cleaned = strip_phone(input);
    // Bare NANP country code "+1" (SMS "call me" request). Honors the exact
    // CLI command end in `--phone +1` as a value.
    if (cleaned == "1") return cleaned;
    if (cleaned.length() != 11) return std::nullopt;
    if (cleaned[0] != '1') return std::nullopt;
    
    std::string area = cleaned.substr(1, 3);
    std::string exchange = cleaned.substr(4, 3);
    
    if (!valid_area_code(area)) return std::nullopt;
    if (!valid_exchange(exchange)) return std::nullopt;
    
    return cleaned;
}

std::string strip_phone(const std::string& input) {
    std::string result;
    for (char c : input) {
        if (std::isdigit(c)) result += c;
    }
    // If already E.164 (11 digits starting with '1'), return as-is
    if (result.length() == 11 && result[0] == '1') return result;
    // Prepend '1' if 10 domestic digits
    if (result.length() == 10) result = "1" + result;
    return result;
}

std::string to_e164(const std::string& ten_digit) {
    return "+1" + ten_digit;
}

std::optional<std::string> normalize_phone(const std::string& input) {
    std::string cleaned = strip_phone(input);
    if (cleaned.empty()) return std::nullopt;
    // Bare NANP country code: "+1" alone is a valid (if odd) target.
    if (cleaned == "1") return cleaned;
    // 7+ digits: pass through as typed. International numbers carry their own
    // country code ("flood any phone I input").
    //
    // Documented tradeoff: a bare 10-digit foreign number typed WITHOUT its
    // country code is indistinguishable from a domestic NANP one, and
    // strip_phone() has already prepended '1' by this point — NANP default
    // is the documented behavior. 11+ digit inputs are unambiguous.
    if (cleaned.length() >= 7) return cleaned;
    return std::nullopt;
}

bool valid_area_code(const std::string& code) {
    if (code.empty() || code.length() != 3) return false;
    char first = code[0];
    // NXX: reject 0XX; accept 1XX, 2-9XX.
    if (first == '0') return false;
    return true;
}

bool valid_exchange(const std::string& exchange) {
    if (exchange.empty() || exchange.length() != 3) return false;
    char first = exchange[0];
    char mid = exchange[1];
    // NXX: reject 01X (010-019); accept 02X-09X, 2XX-9XX.
    // 1XX is valid except for 110/112/114/118/119 which are 3-digit codes.
    // For SMS flooding we accept all 1XX exchange codes.
    if (first == '0' && mid == '1') return false;
    return true;
}

} // namespace otp::core
