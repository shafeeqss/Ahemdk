#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include <optional>
#include <chrono>
#include "core/sms_provider.hpp"
#include "core/sms_template.hpp"
#include "core/rate_limiter.hpp"

namespace otp::core {

struct SmsRecord {
    std::string service;
    std::string phone;
    std::string code;
    std::string message;
    std::string sender;
    bool success;
    int http_code;
    std::string error;
    std::chrono::system_clock::time_point timestamp;
    std::chrono::milliseconds duration_ms;
};

class SmsEngine {
public:
    SmsEngine(const std::string& phone);
    
    // Configure SMS provider
    void configure_provider(const std::string& endpoint,
                           const std::string& auth_token = "",
                           const std::string& content_type = "application/json");
    
    // Send a single SMS via service config
    std::optional<SmsRecord> send_single(const std::string& service_name,
                                           const ServiceConfig& service,
                                           const std::string& code,
                                           const std::string& sender);
    
    // Send batch of SMS messages via service configs
    std::vector<SmsRecord> send_batch(const std::vector<ServiceConfig>& services,
                                       int count = 200,
                                       int delay_seconds = 3,
                                       bool sender_rotation = true);
    
    // Summary of batch results
    std::string summary(const std::vector<SmsRecord>& records) const;
    
    // Save records to file
    bool save_records(const std::vector<SmsRecord>& records, const std::string& output_path);

    // Set the spam body template (default "verify ur account")
    void set_message_template(const std::string& tmpl) { message_template_ = tmpl; }

    // Control whether auto-fields (phone/code/sender) are appended to JSON body
    void set_suppress_auto_fields(bool value) {
        if (provider_) provider_->set_suppress_auto_fields(value);
    }

private:
    std::string phone_;
    std::unique_ptr<SmsProvider> provider_;
    SmsTemplateRegistry template_registry_;
    RateLimiter rate_limiter_;
    bool verbose_ = false;
    std::string message_template_ = "verify ur account"; // default spam body
    
    // Generate a realistic message for a service
    std::string generate_message(const std::string& service_name, const std::string& code);

};

} // namespace otp::core
