#pragma once
#include <string>
#include <random>
#include <unordered_map>

namespace otp::core {

struct Persona {
    std::string first_name;
    std::string last_name;
    std::string email;
    std::string phone;
    std::string country_code;
};

// Generates a synthetic persona for sign-up
Persona generate_persona(const std::string& phone, const std::string& country = "US");

// Generates a random email address
std::string generate_email();

// Generates a random first name
std::string generate_first_name();

// Generates a random last name
std::string generate_last_name();

} // namespace otp::core
