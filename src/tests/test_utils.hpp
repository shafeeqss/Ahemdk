#pragma once
#include <string>
#include <cassert>
#include <iostream>
#include <sstream>
#include <type_traits>
#include <any>

namespace otp::test {

// Simple test framework (inline to avoid multiple definition in single exe)

inline void assert_true(bool condition, const std::string& test_name) {
    if (!condition) {
        std::cerr << "FAIL: " << test_name << "\n";
        throw std::runtime_error("Test failed: " + test_name);
    }
}

inline void assert_false(bool condition, const std::string& test_name) {
    if (condition) {
        std::cerr << "FAIL: " << test_name << "\n";
        throw std::runtime_error("Test failed: " + test_name);
    }
}

// Convert any value to a display string for error messages
inline std::string to_display_string(const auto& val) {
    if constexpr (std::is_same_v<std::decay_t<decltype(val)>, std::string>) {
        return val;
    } else if constexpr (std::is_integral_v<std::decay_t<decltype(val)>>) {
        return std::to_string(val);
    } else {
        return "(value)";
    }
}

inline void assert_eq(const auto& a, const auto& b, const std::string& test_name) {
    if (a != b) {
        std::cerr << "FAIL: " << test_name << " (" << to_display_string(a) << " != " << to_display_string(b) << ")\n";
        throw std::runtime_error("Test failed: " + test_name);
    }
}

inline void assert_ne(const auto& a, const auto& b, const std::string& test_name) {
    if (a == b) {
        std::cerr << "FAIL: " << test_name << "\n";
        throw std::runtime_error("Test failed: " + test_name);
    }
}

} // namespace otp::test
