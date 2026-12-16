#include "core/sms_provider.hpp"
#include <sstream>
#include <nlohmann/json.hpp>
#include <algorithm>
#include <iostream>

namespace otp::core {

GenericSmsProvider::GenericSmsProvider() {
    available_ = true;
}

void GenericSmsProvider::configure(const std::string& endpoint,
                                     const std::string& auth_token,
                                     const std::string& content_type) {
    endpoint_ = endpoint;
    auth_token_ = auth_token;
    content_type_ = content_type.empty() ? "application/json" : content_type;
    if (!endpoint_.empty()) {
        available_ = true;
    }
}

// Replace every occurrence of `token` in `s` with `value`.
static void replace_all(std::string& s, const std::string& token, const std::string& value) {
    size_t pos = 0;
    while ((pos = s.find(token, pos)) != std::string::npos) {
        s.replace(pos, token.size(), value);
        pos += value.size();
    }
}

// 10-digit national form: strip the NANP country code '1' when the phone is
// an 11-digit E.164-with-1 number. International numbers pass through as
// typed (their country code is part of the input and not separable here).
static std::string national_form(const std::string& phone) {
    if (phone.size() == 11 && phone[0] == '1') return phone.substr(1);
    return phone;
}

// Token expansion shared by body templates and URL templates.
// Supports {{phone}}/{{PHONE}}, {{code}}/{{CODE}}, {{sender}}/{{SENDER}}
// (case-insensitive per token) and {{national}}/{{NATIONAL}} — the
// 10-digit national form used by APIs that reject the leading country code.
static std::string expand_tokens(const std::string& input,
                                  const std::string& phone,
                                  const std::string& code,
                                  const std::string& sender,
                                  const std::string& national) {
    std::string result = input;
    replace_all(result, "{{phone}}", phone);
    replace_all(result, "{{PHONE}}", phone);
    replace_all(result, "{{code}}", code);
    replace_all(result, "{{CODE}}", code);
    replace_all(result, "{{sender}}", sender);
    replace_all(result, "{{SENDER}}", sender);
    replace_all(result, "{{national}}", national);
    replace_all(result, "{{NATIONAL}}", national);
    return result;
}

std::string GenericSmsProvider::build_json_body(const ServiceConfig& service,
                                                   const std::string& phone,
                                                   const std::string& code,
                                                   const std::string& sender) const {
    nlohmann::json body = nlohmann::json::object();
    
    // Per-entry suppression wins over the global flag: entries that declare
    // their own body_template fully control the payload.
    const bool suppress = suppress_auto_fields_ || service.suppress_auto_fields;
    
    // Start from body_template
    for (const auto& [key, tmpl] : service.body_template) {
        body[key] = expand_tokens(tmpl, phone, code, sender, national_form(phone));
    }
    
    // Always include phone and code (unless suppressed).
    // A per-entry national_template (e.g. "{{NATIONAL}}") switches the auto
    // phone field to the 10-digit national form.
    if (!suppress) {
        body["phone"] = service.national_template.empty()
                            ? phone
                            : expand_tokens(service.national_template, phone, code, sender, national_form(phone));
        body["code"] = code;
    }
    
    // Add sender if available
    if (!sender.empty() && !suppress) {
        body["sender"] = sender;
    }
    
    return body.dump();
}

std::string GenericSmsProvider::build_form_body(const ServiceConfig& service,
                                                   const std::string& phone,
                                                   const std::string& code,
                                                   const std::string& sender) const {
    std::ostringstream ss;
    bool first = true;
    
    // Per-entry suppression wins over the global flag.
    const bool suppress = suppress_auto_fields_ || service.suppress_auto_fields;
    
    // Start from body_template
    for (const auto& [key, tmpl] : service.body_template) {
        if (!first) ss << "&";
        ss << key << "=" << expand_tokens(tmpl, phone, code, sender, national_form(phone));
        first = false;
    }
    
    // Always include phone and code (unless suppressed). A per-entry
    // national_template (e.g. "{{NATIONAL}}") switches the auto phone field
    // to the 10-digit national form.
    // REGRESSION: this used to append phone=/code= unconditionally, ignoring
    // suppress — so a form entry with its own body_template (e.g. flipkart's
    // loginId) got duplicate auto fields. build_json_body gated them
    // correctly; build_form_body now matches.
    if (!suppress) {
        std::string auto_phone = service.national_template.empty()
                                     ? phone
                                     : expand_tokens(service.national_template, phone, code, sender, national_form(phone));
        if (!first) ss << "&";
        ss << "phone=" << auto_phone;
        ss << "&code=" << code;
        first = false;
    }

    // Add sender if available
    if (!sender.empty() && !suppress) {
        if (!first) ss << "&";
        ss << "sender=" << sender;
        first = false;
    }
    
    return ss.str();
}

// Curl callback for writing response body
static size_t write_callback(void* ptr, size_t size, size_t nmemb, void* user) {
    auto* body = static_cast<std::string*>(user);
    body->append(static_cast<char*>(ptr), size * nmemb);
    return size * nmemb;
}

// Curl callback for parsing response headers
static size_t header_callback(char* ptr, size_t size, size_t nmemb, void* user) {
    auto* headers = static_cast<std::unordered_map<std::string, std::string>*>(user);
    std::string line(ptr, size * nmemb);
    if (line.size() > 3 && line[3] == ':') {
        auto pos = line.find(':');
        std::string key = line.substr(0, pos);
        std::string value = line.substr(pos + 1);
        while (!value.empty() && value[0] == ' ') value.erase(0, 1);
        (*headers)[key] = value;
    }
    return size * nmemb;
}

std::optional<SmsSendResult> GenericSmsProvider::send(const ServiceConfig& service,
                                                        const std::string& phone,
                                                        const std::string& code,
                                                        const std::string& sender) {
    if (!available_) {
        return std::nullopt;
    }
    
    auto start = std::chrono::system_clock::now();
    
    // Determine endpoint: service.url takes priority, falls back to endpoint_.
    // The URL itself may carry {{phone}}/{{code}}/{{sender}} tokens (GET-style
    // APIs that put the number in the query string, e.g. redbus).
    std::string url = !service.url.empty() ? service.url : endpoint_;
    if (url.empty()) {
        return std::nullopt;
    }
    url = expand_tokens(url, phone, code, sender, national_form(phone));
    
    // Determine content type: service headers override, falls back to content_type_
    std::string content_type = content_type_;
    auto it = service.headers.find("Content-Type");
    if (it != service.headers.end()) {
        content_type = it->second;
    }
    
    // Build body based on content type
    std::string body;
    if (content_type.find("application/x-www-form-urlencoded") != std::string::npos ||
        content_type.find("multipart/form-data") != std::string::npos) {
        body = build_form_body(service, phone, code, sender);
    } else {
        body = build_json_body(service, phone, code, sender);
    }
    
    CURL* easy = curl_easy_init();
    if (!easy) {
        auto end = std::chrono::system_clock::now();
        SmsSendResult result;
        result.success = false;
        result.http_code = 0;
        result.error = "curl_easy_init failed";
        result.duration_ms = std::chrono::duration_cast<std::chrono::milliseconds>(end - start);
        return result;
    }
    
    curl_easy_setopt(easy, CURLOPT_URL, url.c_str());
    
    // Set User-Agent (libcurl defaults to libcurl/x.x.x which some APIs rate-limit)
    curl_easy_setopt(easy, CURLOPT_USERAGENT, "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36");
    
    // Set HTTP method (GET, POST, PUT, DELETE)
    std::string method = service.method.empty() ? "POST" : service.method;
    if (method == "GET") {
        curl_easy_setopt(easy, CURLOPT_HTTPGET, 1L);
    } else if (method == "PUT") {
        curl_easy_setopt(easy, CURLOPT_CUSTOMREQUEST, "PUT");
        curl_easy_setopt(easy, CURLOPT_POSTFIELDS, body.c_str());
        curl_easy_setopt(easy, CURLOPT_POSTFIELDSIZE, static_cast<long>(body.size()));
    } else if (method == "DELETE") {
        curl_easy_setopt(easy, CURLOPT_CUSTOMREQUEST, "DELETE");
    } else {
        // Default POST
        curl_easy_setopt(easy, CURLOPT_POST, 1L);
        curl_easy_setopt(easy, CURLOPT_POSTFIELDS, body.c_str());
        curl_easy_setopt(easy, CURLOPT_POSTFIELDSIZE, static_cast<long>(body.size()));
    }
    
    // Timeout from service config or default
    curl_easy_setopt(easy, CURLOPT_CONNECTTIMEOUT, 5L);
    curl_easy_setopt(easy, CURLOPT_TIMEOUT, static_cast<long>(30));
    
    // Follow redirects
    curl_easy_setopt(easy, CURLOPT_FOLLOWLOCATION, 1L);
    curl_easy_setopt(easy, CURLOPT_MAXREDIRS, 5L);
    
    // Set custom headers from service config
    struct curl_slist* headers = nullptr;
    for (const auto& [key, value] : service.headers) {
        headers = curl_slist_append(headers, (key + ": " + value).c_str());
    }
    // Add Content-Type header (only when the service didn't define its own —
    // duplicating it yields "application/json,application/json" and strict
    // servers answer 415)
    if (service.headers.find("Content-Type") == service.headers.end()) {
        headers = curl_slist_append(headers, ("Content-Type: " + content_type).c_str());
    }
    // Add auth token if present
    auto auth_it = service.headers.find("Authorization");
    if (auth_it != service.headers.end()) {
        headers = curl_slist_append(headers, ("Authorization: " + auth_it->second).c_str());
    }
    curl_easy_setopt(easy, CURLOPT_HTTPHEADER, headers);
    
    // Debug: log what we're sending
    std::cerr << "[DEBUG] send: url=" << url << " body=" << body << "\n";
    std::cerr << "[DEBUG] send: headers=";
    for (const auto& [key, value] : service.headers) {
        std::cerr << key << "=" << value << " ";
    }
    std::cerr << "content_type=" << content_type << "\n";
    
    // Response callback
    std::string response_body;
    curl_easy_setopt(easy, CURLOPT_WRITEFUNCTION, write_callback);
    curl_easy_setopt(easy, CURLOPT_WRITEDATA, &response_body);
    
    // Parse response headers via callback
    std::unordered_map<std::string, std::string> resp_headers;
    curl_easy_setopt(easy, CURLOPT_HEADERFUNCTION, header_callback);
    curl_easy_setopt(easy, CURLOPT_HEADERDATA, &resp_headers);
    
    CURLcode curl_res = curl_easy_perform(easy);
    
    long http_code = 0;
    curl_easy_getinfo(easy, CURLINFO_RESPONSE_CODE, &http_code);
    
    curl_slist_free_all(headers);
    curl_easy_cleanup(easy);
    
    auto end = std::chrono::system_clock::now();
    
    SmsSendResult result;
    if (curl_res == CURLE_OK) {
        bool http_ok = http_code >= 200 && http_code < 300;
        bool pattern_ok = true;
        if (!service.expected_success_pattern.empty()) {
            // Case-insensitive search for the expected success pattern in response body
            std::string lower_body = response_body;
            std::string lower_pattern = service.expected_success_pattern;
            std::transform(lower_body.begin(), lower_body.end(), lower_body.begin(), ::tolower);
            std::transform(lower_pattern.begin(), lower_pattern.end(), lower_pattern.begin(), ::tolower);
            pattern_ok = lower_body.find(lower_pattern) != std::string::npos;
        }
        result.success = http_ok && pattern_ok;
        result.http_code = static_cast<int>(http_code);
        result.message = response_body;
        if (!pattern_ok) {
            result.error = "Response missing expected pattern: " + service.expected_success_pattern;
        } else {
            result.error = "";
        }
        std::cerr << "[DEBUG] send: HTTP " << http_code << " pattern=" << service.expected_success_pattern
                  << " http_ok=" << (http_ok ? "1" : "0") << " pattern_ok=" << (pattern_ok ? "1" : "0")
                  << " success=" << (result.success ? "1" : "0")
                  << " body=" << response_body.substr(0, 200) << "\n";
    } else {
        result.success = false;
        result.http_code = 0;
        result.error = std::string(curl_easy_strerror(curl_res));
        std::cerr << "[DEBUG] send: curl error=" << result.error << "\n";
    }
    result.duration_ms = std::chrono::duration_cast<std::chrono::milliseconds>(end - start);
    
    return result;
}

bool GenericSmsProvider::is_available() {
    return available_;
}

std::string GenericSmsProvider::name() const {
    return "generic-http";
}

void GenericSmsProvider::set_suppress_auto_fields(bool value) {
    suppress_auto_fields_ = value;
}

} // namespace otp::core
