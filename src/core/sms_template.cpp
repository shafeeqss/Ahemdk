#include "core/sms_template.hpp"

namespace otp::core {

std::string SmsTemplateRegistry::random_code(int length) {
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<int> dist(0, 999999);
    
    std::ostringstream ss;
    ss << std::setw(length) << std::setfill('0') << dist(gen);
    return ss.str();
}

} // namespace otp::core
