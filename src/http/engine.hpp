#pragma once
#include <string>
#include <optional>
#include <unordered_map>
#include <memory>
#include <functional>
#include <chrono>
#include <curl/curl.h>

namespace otp::http {

struct HttpRequest {
    std::string method;
    std::string url;
    std::unordered_map<std::string, std::string> headers;
    std::string body;
    std::string content_type;
    std::chrono::seconds timeout{30};
};

struct HttpResponse {
    int status_code;
    std::string body;
    std::unordered_map<std::string, std::string> headers;
    std::chrono::milliseconds duration_ms;
    bool success;
};

class HttpEngine {
public:
    HttpEngine();
    ~HttpEngine();
    
    // Send a request and return response
    std::optional<HttpResponse> send(const HttpRequest& req);
    
    // Send GET request
    std::optional<HttpResponse> get(const std::string& url);
    
    // Send POST request
    std::optional<HttpResponse> post(const std::string& url, 
                                   const std::string& body,
                                   const std::string& content_type = "application/json");
    
    // Send PUT request
    std::optional<HttpResponse> put(const std::string& url,
                                  const std::string& body,
                                  const std::string& content_type = "application/json");
    
    // Set default headers
    void set_default_headers(const std::unordered_map<std::string, std::string>& headers);
    
    // Set proxy
    void set_proxy(const std::string& host, int port);
    
    // Get curl error string
    std::string last_error() const;

private:
    bool curl_initialized_ = false;
    bool easy_available_ = false;
    std::string error_buffer_;
    std::unordered_map<std::string, std::string> default_headers_;
    std::string proxy_host_;
    int proxy_port_ = 0;
    
    void init();
    void cleanup();
    HttpResponse build_response(int code, const std::string& body,
                               const std::unordered_map<std::string, std::string>& headers,
                               long http_code, curl_off_t total_time_ms);
};

} // namespace otp::http
