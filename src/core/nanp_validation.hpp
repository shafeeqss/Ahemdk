#pragma once
#include <string>
#include <optional>
#include <regex>

namespace otp::core {

// Validates a NANP (North American Numbering Plan) phone number.
// Returns E.164 format if valid, nullopt otherwise.
// Rules:
// - Must match ^\+1[2-9]\d{9}$ (11 digits starting with +1)
// - Area code: 0XX rejected; 1XX accepted (special purpose like 811/911)
// - Exchange: 01X and 1XX rejected; 02X-09X accepted
// - 9-digit subscriber number
std::optional<std::string> validate_nanp(const std::string& input);

// Strips formatting from a phone number (e.g. "+1 (234) 567-8901" → "12345678901")
std::string strip_phone(const std::string& input);

// Normalizes ANY phone number for flooding (TBomb behaviour):
// - "+1 (234) 567-8901" / "2345678901" → "12345678901" (NANP: prepend 1)
// - "+91 98765 43210" / "919876543210" → "919876543210" (international:
//   keep the digits as typed — the country code is part of the input)
// - fewer than 7 digits → nullopt (too short to be a real number)
std::optional<std::string> normalize_phone(const std::string& input);

// Formats a 10-digit number to E.164
std::string to_e164(const std::string& ten_digit);

// Validates area code: rejects 0XX; accepts 1XX (special purpose)
bool valid_area_code(const std::string& code);

// Validates exchange code: rejects 01X and 1XX; accepts 02X-09X
bool valid_exchange(const std::string& exchange);

} // namespace otp::core
