#include "tests/test_utils.hpp"
#include "core/nanp_validation.hpp"
#include "core/synthetic_persona.hpp"
#include "core/rate_limiter.hpp"
#include "core/response_parser.hpp"
#include <iostream>
#include <string>

// Forward declarations from individual test files
extern void run_nanp_tests();
extern void run_rate_limiter_tests();
extern void run_response_parser_tests();
extern void run_sms_provider_tests();

int main() {
    int passed = 0;
    int failed = 0;
    
    // Test NANP validation
    try {
        // Valid number (E.164 format)
        auto result = otp::core::validate_nanp("+12025551234");
        otp::test::assert_true(result.has_value(), "valid_nanp");
        passed++;
    } catch (...) {
        failed++;
    }
    
    try {
        // Invalid number
        auto result = otp::core::validate_nanp("+10005551234");
        otp::test::assert_true(!result.has_value(), "invalid_nanp");
        passed++;
    } catch (...) {
        failed++;
    }
    
    try {
        // Strip phone
        auto stripped = otp::core::strip_phone("+1 (234) 567-8901");
        otp::test::assert_eq(stripped, "12345678901", "strip_phone");
        passed++;
    } catch (...) {
        failed++;
    }
    
    try {
        // E.164 format
        auto formatted = otp::core::to_e164("2345678901");
        otp::test::assert_eq(formatted, "+12345678901", "to_e164");
        passed++;
    } catch (...) {
        failed++;
    }
    
    // Test synthetic persona
    try {
        auto persona = otp::core::generate_persona("+12025551234", "US");
        otp::test::assert_true(!persona.first_name.empty(), "persona_name");
        otp::test::assert_true(!persona.last_name.empty(), "persona_last_name");
        otp::test::assert_true(!persona.email.empty(), "persona_email");
        otp::test::assert_true(persona.email.find("@gmail.com") != std::string::npos, "persona_email_domain");
        passed += 4;
    } catch (...) {
        failed++;
    }
    
    // Test rate limiter
    try {
        otp::core::RateLimiter limiter;
        auto allowed = limiter.should_allow("+1234567890", "127.0.0.1");
        otp::test::assert_true(!allowed.has_value(), "rate_allow");
        passed++;
    } catch (...) {
        failed++;
    }
    
    // Test response parser
    try {
        auto status = otp::core::parse_response("OK", 200, {});
        otp::test::assert_eq(status, otp::core::ResponseStatus::SUCCESS, "parse_success");
        passed++;
    } catch (...) {
        failed++;
    }
    
    try {
        auto status = otp::core::parse_response("Rate limit exceeded", 429, {});
        otp::test::assert_eq(status, otp::core::ResponseStatus::RATE_LIMITED, "parse_rate_limit");
        passed++;
    } catch (...) {
        failed++;
    }
    
    // Run additional tests from individual test files
    run_nanp_tests();
    run_rate_limiter_tests();
    run_response_parser_tests();
    run_sms_provider_tests();
    
    std::cout << "Tests passed: " << passed << "\n";
    std::cout << "Tests failed: " << failed << "\n";
    
    return failed > 0 ? 1 : 0;
}
