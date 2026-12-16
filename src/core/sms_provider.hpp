#pragma once
#include <string>
#include <optional>
#include <unordered_map>
#include <chrono>
#include <vector>
#include <curl/curl.h>

namespace otp::core {

struct SmsSendResult {
    bool success;
    int http_code;
    std::string message;
    std::string error;
    std::chrono::milliseconds duration_ms;
};

// Per-service config from sitepack
struct ServiceConfig {
    std::string name;
    std::string url;
    std::string method;
    std::unordered_map<std::string, std::string> headers;
    std::unordered_map<std::string, std::string> body_template;
    std::string expected_success_pattern;
    bool requires_browser = false;
    bool suppress_auto_fields = false;
    // Per-entry template for the auto "phone" field (e.g. "{{NATIONAL}}" for
    // APIs that want the 10-digit national number instead of E.164-with-1).
    // Empty = use the validated phone as-is.
    std::string national_template;
};

// Abstract SMS provider interface
class SmsProvider {
public:
    virtual ~SmsProvider() = default;
    
    // Send an SMS to a phone number via HTTP POST to service_url
    virtual std::optional<SmsSendResult> send(const ServiceConfig& service,
                                              const std::string& phone,
                                              const std::string& code,
                                              const std::string& sender) = 0;
    
    // Check if provider is available
    virtual bool is_available() = 0;
    
    // Get provider name
    virtual std::string name() const = 0;

    // Control whether auto-fields (phone/code/sender) are appended to JSON body
    virtual void set_suppress_auto_fields(bool value) = 0;
};

// Generic HTTP-based SMS provider
// Supports JSON and form-encoded payloads, per-service headers, and auth token injection
class GenericSmsProvider : public SmsProvider {
public:
    GenericSmsProvider();
    
    // Configure with endpoint URL and optional auth
    void configure(const std::string& endpoint, 
                   const std::string& auth_token = "",
                   const std::string& content_type = "application/json");
    
    std::optional<SmsSendResult> send(const ServiceConfig& service,
                                      const std::string& phone,
                                      const std::string& code,
                                      const std::string& sender) override;
    
    bool is_available() override;
    std::string name() const override;
    void set_suppress_auto_fields(bool value) override;

    // Public so the test suite can exercise the body builders directly
    // (tests/test_sms_provider.cpp). They are pure functions of their
    // arguments — no HTTP involved.
    // Build JSON body from service body_template
    std::string build_json_body(const ServiceConfig& service,
                                const std::string& phone,
                                const std::string& code,
                                const std::string& sender) const;

    // Build form-encoded body from service body_template
    std::string build_form_body(const ServiceConfig& service,
                                const std::string& phone,
                                const std::string& code,
                                const std::string& sender) const;

private:
    
    std::string endpoint_;
    std::string auth_token_;
    std::string content_type_;
    bool available_ = false;
    bool suppress_auto_fields_ = false;
};

} // namespace otp::core
