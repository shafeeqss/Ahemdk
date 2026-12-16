#include "browser/stealth.hpp"
#include <algorithm>

namespace otp::browser {

std::vector<StealthPatch> get_stealth_patches() {
    std::vector<StealthPatch> patches;
    
    // Patch navigator.webdriver
    patches.push_back({
        "webdriver",
        R"(Object.defineProperty(navigator, 'webdriver', { get: () => false }))"
    });
    
    // Patch chrome runtime
    patches.push_back({
        "chrome",
        R"(Object.defineProperty(navigator, 'chrome', { get: () => ({ rj: 1 }) }))"
    });
    
    // Patch plugins
    patches.push_back({
        "plugins",
        R"(Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4] }))"
    });
    
    // Patch headless
    patches.push_back({
        "headless",
        R"(Object.defineProperty(navigator, 'headless', { get: () => false }))"
    });
    
    return patches;
}

} // namespace otp::browser
