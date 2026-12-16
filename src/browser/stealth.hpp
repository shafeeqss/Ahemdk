#pragma once
#include <string>
#include <unordered_map>
#include <vector>

namespace otp::browser {

// Browser stealth patches for Playwright
struct StealthPatch {
    std::string name;
    std::string javascript;
};

// Generates stealth patches
std::vector<StealthPatch> get_stealth_patches();

} // namespace otp::browser
