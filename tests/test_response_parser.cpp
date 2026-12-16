#include "tests/test_utils.hpp"
#include "core/response_parser.hpp"
#include <iostream>

// Response parser tests — called from test_main.cpp
void run_response_parser_tests() {
    int passed = 0;
    int failed = 0;
    
    // Test success parsing
    try {
        auto status = otp::core::parse_response("OK", 200, {});
        otp::test::assert_eq(status, otp::core::ResponseStatus::SUCCESS, "parse_200");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test rate limit parsing
    try {
        auto status = otp::core::parse_response("Rate limit exceeded", 429, {});
        otp::test::assert_eq(status, otp::core::ResponseStatus::RATE_LIMITED, "parse_429");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test API error parsing
    try {
        auto status = otp::core::parse_response("Invalid request", 400, {});
        otp::test::assert_eq(status, otp::core::ResponseStatus::API_ERROR, "parse_400");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test invalid number parsing
    try {
        auto status = otp::core::parse_response("Invalid phone number", 400, {});
        otp::test::assert_eq(status, otp::core::ResponseStatus::INVALID_NUMBER, "parse_invalid_number");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test server error parsing
    try {
        auto status = otp::core::parse_response("Internal error", 500, {});
        otp::test::assert_eq(status, otp::core::ResponseStatus::API_ERROR, "parse_500");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test is_rate_limited
    try {
        otp::test::assert_true(otp::core::is_rate_limited("Rate limit exceeded", 429), "is_rate_limited_1");
        otp::test::assert_true(otp::core::is_rate_limited("Too many requests", 429), "is_rate_limited_2");
        otp::test::assert_true(otp::core::is_rate_limited("Request limit reached", 429), "is_rate_limited_3");
        otp::test::assert_true(!otp::core::is_rate_limited("OK", 200), "is_rate_limited_4");
        passed += 4;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test extract_error
    try {
        auto err = otp::core::extract_error("{\"error\": \"Something went wrong\"}");
        otp::test::assert_true(err.has_value(), "extract_error_has_value");
        otp::test::assert_eq(*err, "Something went wrong", "extract_error_value");
        passed += 2;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test ALREADY_SENT detection
    try {
        otp::test::assert_eq(otp::core::parse_response("Already sent", 200, {}),
                              otp::core::ResponseStatus::ALREADY_SENT, "already_sent_1");
        otp::test::assert_eq(otp::core::parse_response("OTP already sent", 200, {}),
                              otp::core::ResponseStatus::ALREADY_SENT, "already_sent_2");
        otp::test::assert_eq(otp::core::parse_response("Code already sent", 200, {}),
                              otp::core::ResponseStatus::ALREADY_SENT, "already_sent_3");
        passed += 3;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test GEO_BLOCKED detection
    try {
        otp::test::assert_eq(otp::core::parse_response("Geo blocked", 200, {}),
                              otp::core::ResponseStatus::GEO_BLOCKED, "geo_blocked_1");
        otp::test::assert_eq(otp::core::parse_response("Geoblock", 200, {}),
                              otp::core::ResponseStatus::GEO_BLOCKED, "geo_blocked_2");
        otp::test::assert_eq(otp::core::parse_response("Not available in your country", 200, {}),
                              otp::core::ResponseStatus::GEO_BLOCKED, "geo_blocked_3");
        otp::test::assert_eq(otp::core::parse_response("Region not supported", 200, {}),
                              otp::core::ResponseStatus::GEO_BLOCKED, "geo_blocked_4");
        passed += 4;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test VOIP_REJECTED detection
    try {
        otp::test::assert_eq(otp::core::parse_response("VoIP number", 200, {}),
                              otp::core::ResponseStatus::VOIP_REJECTED, "voip_1");
        otp::test::assert_eq(otp::core::parse_response("Virtual number", 200, {}),
                              otp::core::ResponseStatus::VOIP_REJECTED, "voip_2");
        otp::test::assert_eq(otp::core::parse_response("Toll free", 200, {}),
                              otp::core::ResponseStatus::VOIP_REJECTED, "voip_3");
        otp::test::assert_eq(otp::core::parse_response("Premium rate", 200, {}),
                              otp::core::ResponseStatus::VOIP_REJECTED, "voip_4");
        passed += 4;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test CAPTCHA detection
    try {
        otp::test::assert_eq(otp::core::parse_response("Captcha required", 200, {}),
                              otp::core::ResponseStatus::CAPTCHA, "captcha_1");
        otp::test::assert_eq(otp::core::parse_response("Recaptcha", 200, {}),
                              otp::core::ResponseStatus::CAPTCHA, "captcha_2");
        otp::test::assert_eq(otp::core::parse_response("Verify you are human", 200, {}),
                              otp::core::ResponseStatus::CAPTCHA, "captcha_3");
        otp::test::assert_eq(otp::core::parse_response("Bot detected", 200, {}),
                              otp::core::ResponseStatus::CAPTCHA, "captcha_4");
        passed += 4;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test BROKEN detection
    try {
        otp::test::assert_eq(otp::core::parse_response("Service unavailable", 200, {}),
                              otp::core::ResponseStatus::BROKEN, "broken_1");
        otp::test::assert_eq(otp::core::parse_response("Service is down", 200, {}),
                              otp::core::ResponseStatus::BROKEN, "broken_2");
        otp::test::assert_eq(otp::core::parse_response("Service is broken", 200, {}),
                              otp::core::ResponseStatus::BROKEN, "broken_3");
        passed += 3;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test UNKNOWN for unknown response
    try {
        otp::test::assert_eq(otp::core::parse_response("Unknown response", 200, {}),
                              otp::core::ResponseStatus::UNKNOWN, "unknown");
        passed += 1;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    std::cout << "Response parser tests passed: " << passed << "\n";
    std::cout << "Response parser tests failed: " << failed << "\n";
}
