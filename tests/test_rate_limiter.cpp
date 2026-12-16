#include "tests/test_utils.hpp"
#include "core/rate_limiter.hpp"
#include <chrono>
#include <thread>
#include <iostream>

// Rate limiter tests — called from test_main.cpp
void run_rate_limiter_tests() {
    int passed = 0;
    int failed = 0;
    
    // Test basic allow
    try {
        otp::core::RateLimiter limiter;
        auto allowed = limiter.should_allow("+1234567890", "127.0.0.1");
        otp::test::assert_true(!allowed.has_value(), "rate_allow_initial");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test rate limit after 10 requests
    try {
        otp::core::RateLimiter limiter;
        for (int i = 0; i < 10; ++i) {
            limiter.record_request("+1234567890", "127.0.0.1");
        }
        auto allowed = limiter.should_allow("+1234567890", "127.0.0.1");
        otp::test::assert_true(allowed.has_value(), "rate_limit_10");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test exponential backoff
    try {
        otp::core::RateLimiter limiter;
        auto delay1 = limiter.backoff_delay(0);
        auto delay2 = limiter.backoff_delay(1);
        auto delay3 = limiter.backoff_delay(2);
        otp::test::assert_true(delay2.count() > delay1.count(), "backoff_increases");
        otp::test::assert_true(delay3.count() > delay2.count(), "backoff_increases_2");
        passed += 2;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test cleanup — after cleanup, state is still readable
    try {
        otp::core::RateLimiter limiter;
        for (int i = 0; i < 10; ++i) {
            limiter.record_request("+1234567890", "127.0.0.1");
        }
        limiter.cleanup();
        auto state = limiter.get_state("+1234567890");
        // Timestamps are current, so cleanup doesn't remove them
        otp::test::assert_true(state.timestamps.size() == 10, "cleanup_keeps_recent");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    // Test per-phone limit reached after 10 requests
    try {
        otp::core::RateLimiter limiter;
        // 10 requests from same phone, same IP
        for (int i = 0; i < 10; ++i) {
            limiter.record_request("+1234567890", "127.0.0.1");
        }
        // Should be rate limited (per-phone limit = 10)
        auto allowed = limiter.should_allow("+1234567890", "127.0.0.1");
        otp::test::assert_true(allowed.has_value(), "per_phone_limit_reached");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }
    
    std::cout << "Rate limiter tests passed: " << passed << "\n";
    std::cout << "Rate limiter tests failed: " << failed << "\n";
}
