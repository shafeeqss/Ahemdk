#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include <random>
#include <sstream>
#include <iomanip>

namespace otp::core {

class SmsTemplateRegistry {
public:
    // Generate a random verification code
    static std::string random_code(int length = 6);
    
private:
};

} // namespace otp::core
