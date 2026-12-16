#include "tests/test_utils.hpp"
#include "core/nanp_validation.hpp"
#include <iostream>

// NANP validation tests — called from test_main.cpp
void run_nanp_tests() {
    int passed = 0;
    int failed = 0;
    
    // Test valid numbers
    std::vector<std::string> valid = {
        "+12025551234",  // DC area code
        "+13105551234",  // LA area code
        "+14155551234",  // SF area code
        "+12125551234",  // NY area code
        "+19025551234",  // WA area code
    };
    
    for (const auto& num : valid) {
        try {
            auto result = otp::core::validate_nanp(num);
            if (result.has_value()) {
                passed++;
            } else {
                std::cerr << "FAIL: valid number rejected: " << num << "\n";
                failed++;
            }
        } catch (const std::exception& e) {
            std::cerr << "FAIL: exception for valid number: " << num << " (" << e.what() << ")\n";
            failed++;
        }
    }
    
    // Test invalid numbers
    std::vector<std::string> invalid = {
        "+10005551234",  // Area code starts with 0
        "+123456789",    // 9 digits
        "+123456789012", // 12 digits
        "invalid",       // Non-numeric
        "",              // Empty
    };
    
    for (const auto& num : invalid) {
        try {
            auto result = otp::core::validate_nanp(num);
            if (!result.has_value()) {
                passed++;
            } else {
                std::cerr << "FAIL: invalid number accepted: " << num << "\n";
                failed++;
            }
        } catch (const std::exception& e) {
            std::cerr << "FAIL: exception for invalid number: " << num << " (" << e.what() << ")\n";
            failed++;
        }
    }
    
    // Test strip_phone
    try {
        otp::test::assert_eq(otp::core::strip_phone("+1 (234) 567-8901"), "12345678901", "strip_1");
        otp::test::assert_eq(otp::core::strip_phone("12345678901"), "12345678901", "strip_2");
        otp::test::assert_eq(otp::core::strip_phone("2345678901"), "12345678901", "strip_3");
        otp::test::assert_eq(otp::core::strip_phone("+12345678901"), "12345678901", "strip_4");
        passed += 4;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: strip_phone exception: " << e.what() << "\n";
        failed += 4;
    }
    
    // Test to_e164
    try {
        otp::test::assert_eq(otp::core::to_e164("2345678901"), "+12345678901", "e164_1");
        otp::test::assert_eq(otp::core::to_e164("234567890"), "+1234567890", "e164_2");
        passed += 2;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: to_e164 exception: " << e.what() << "\n";
        failed += 2;
    }
    
    // Test N11 area codes (should be valid)
    try {
        auto r1 = otp::core::validate_nanp("+11115551234");  // 111 area code
        otp::test::assert_true(r1.has_value(), "n11_area_111");
        auto r2 = otp::core::validate_nanp("+19115551234");  // 911 area code
        otp::test::assert_true(r2.has_value(), "n11_area_911");
        // N11 area codes should be rejected
        auto r3 = otp::core::validate_nanp("+10115551234");  // 011 area code
        otp::test::assert_true(!r3.has_value(), "n11_area_011");
        passed += 3;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: N11 area code test: " << e.what() << "\n";
        failed += 3;
    }
    
    // Test 01X exchange codes (should be rejected)
    try {
        auto r1 = otp::core::validate_nanp("+12020151234");  // 010 exchange
        otp::test::assert_true(!r1.has_value(), "01x_exchange_010");
        auto r2 = otp::core::validate_nanp("+12020191234");  // 019 exchange
        otp::test::assert_true(!r2.has_value(), "01x_exchange_019");
        // 020-099 exchange should be valid
        auto r3 = otp::core::validate_nanp("+12020251234");  // 020 exchange
        otp::test::assert_true(r3.has_value(), "02x_exchange_020");
        auto r4 = otp::core::validate_nanp("+12020951234");  // 090 exchange
        otp::test::assert_true(r4.has_value(), "02x_exchange_090");
        passed += 4;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: 01X exchange test: " << e.what() << "\n";
        failed += 4;
    }
    
    // Test 1XX exchange codes (now valid per corrected NANP spec)
    try {
        auto r1 = otp::core::validate_nanp("+12021051234");  // 100 exchange
        otp::test::assert_true(r1.has_value(), "1xx_exchange_100");
        auto r2 = otp::core::validate_nanp("+12021951234");  // 190 exchange
        otp::test::assert_true(r2.has_value(), "1xx_exchange_190");
        passed += 2;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: 1XX exchange test: " << e.what() << "\n";
        failed += 2;
    }
    
    // Test normalize_phone — TBomb-style "any phone I input"
    try {
        // NANP: 10 domestic digits get the country code prepended
        auto n1 = otp::core::normalize_phone("15551234567");
        otp::test::assert_eq(n1.value_or(""), "15551234567", "norm_nanp_10");
        auto n2 = otp::core::normalize_phone("+1 (555) 123-4567");
        otp::test::assert_eq(n2.value_or(""), "15551234567", "norm_nanp_formatted");
        auto n3 = otp::core::normalize_phone("15551234567");
        otp::test::assert_eq(n3.value_or(""), "15551234567", "norm_nanp_e164");
        // International: kept as typed (country code is part of the input)
        auto n4 = otp::core::normalize_phone("+91 98765 43210");
        otp::test::assert_eq(n4.value_or(""), "919876543210", "norm_intl_plus");
        auto n5 = otp::core::normalize_phone("919876543210");
        otp::test::assert_eq(n5.value_or(""), "919876543210", "norm_intl_bare");
        auto n6 = otp::core::normalize_phone("+44 7700 900123");
        otp::test::assert_eq(n6.value_or(""), "447700900123", "norm_intl_uk");
        // Too short / empty → nullopt
        otp::test::assert_true(!otp::core::normalize_phone("123456").has_value(), "norm_too_short");
        otp::test::assert_true(!otp::core::normalize_phone("").has_value(), "norm_empty");
        passed += 8;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: normalize_phone exception: " << e.what() << "\n";
        failed += 8;
    }

    std::cout << "NANP tests passed: " << passed << "\n";
    std::cout << "NANP tests failed: " << failed << "\n";
}
