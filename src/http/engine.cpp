#include "http/engine.hpp"
#include <curl/curl.h>
#include <sstream>
#include <algorithm>

namespace otp::http {

HttpEngine::HttpEngine() : curl_initialized_(false) {
    init();
}

HttpEngine::~HttpEngine() {
    // Don't call curl_global_cleanup - curl handles are cleaned up per-request
    // and curl_global_cleanup can corrupt state during active writes
}

void HttpEngine::init() {
    curl_initialized_ = (curl_global_init(CURL_GLOBAL_DEFAULT) == CURLE_OK);
    error_buffer_.resize(256);
}

void HttpEngine::cleanup() {
    curl_global_cleanup();
    curl_initialized_ = false;
}

static size_t header_callback(char* ptr, size_t size, size_t nmemb, void* user) {
    auto* headers = static_cast<std::unordered_map<std::string, std::string>*>(user);
    std::string line(ptr, size * nmemb);
    // HTTP response headers start with "HTTP/1.x STATUS"
    // We parse key: value pairs
    if (line.size() > 3 && line[3] == ':') {
        auto pos = line.find(':');
        std::string key = line.substr(0, pos);
        std::string value = line.substr(pos + 1);
        // Trim leading whitespace from value
        while (!value.empty() && value[0] == ' ') value.erase(0, 1);
        (*headers)[key] = value;
    }
    return size * nmemb;
}

std::optional<HttpResponse> HttpEngine::send(const HttpRequest& req) {
    // Create a fresh easy handle for each request
    CURL* easy = curl_easy_init();
    if (!easy) return std::nullopt;
    
    curl_easy_setopt(easy, CURLOPT_URL, req.url.c_str());
    curl_easy_setopt(easy, CURLOPT_CUSTOMREQUEST, req.method.c_str());
    curl_easy_setopt(easy, CURLOPT_TIMEOUT, static_cast<long>(req.timeout.count()));
    
    // Set default headers
    struct curl_slist* headers = nullptr;
    for (const auto& [key, value] : default_headers_) {
        headers = curl_slist_append(headers, (key + ": " + value).c_str());
    }
    for (const auto& [key, value] : req.headers) {
        headers = curl_slist_append(headers, (key + ": " + value).c_str());
    }
    curl_easy_setopt(easy, CURLOPT_HTTPHEADER, headers);
    
    // Request body
    if (!req.body.empty()) {
        curl_easy_setopt(easy, CURLOPT_POSTFIELDS, req.body.c_str());
    }
    
    // Response callback
    std::string response_body;
    curl_easy_setopt(easy, CURLOPT_WRITEFUNCTION, [](void* ptr, size_t size, size_t nmemb, void* user) {
        auto* body = static_cast<std::string*>(user);
        body->append(static_cast<char*>(ptr), size * nmemb);
        return size * nmemb;
    });
    curl_easy_setopt(easy, CURLOPT_WRITEDATA, &response_body);
    
    // Parse response headers via callback
    std::unordered_map<std::string, std::string> resp_headers;
    curl_easy_setopt(easy, CURLOPT_HEADERFUNCTION, header_callback);
    curl_easy_setopt(easy, CURLOPT_HEADERDATA, &resp_headers);
    
    // Timing — measure total wall-clock time
    CURLcode code = curl_easy_perform(easy);
    curl_off_t total_time = 0;
    curl_easy_getinfo(easy, CURLINFO_TOTAL_TIME_T, &total_time);
    
    long http_code = 0;
    curl_easy_getinfo(easy, CURLINFO_RESPONSE_CODE, &http_code);
    
    auto resp = build_response(code, response_body, resp_headers, http_code, total_time);
    
    curl_slist_free_all(headers);
    curl_easy_cleanup(easy);
    return resp;
}

std::optional<HttpResponse> HttpEngine::get(const std::string& url) {
    HttpRequest req;
    req.method = "GET";
    req.url = url;
    return send(req);
}

std::optional<HttpResponse> HttpEngine::post(const std::string& url, 
                                             const std::string& body,
                                             const std::string& content_type) {
    HttpRequest req;
    req.method = "POST";
    req.url = url;
    req.body = body;
    req.content_type = content_type;
    req.headers["Content-Type"] = content_type;
    return send(req);
}

std::optional<HttpResponse> HttpEngine::put(const std::string& url,
                                            const std::string& body,
                                            const std::string& content_type) {
    HttpRequest req;
    req.method = "PUT";
    req.url = url;
    req.body = body;
    req.content_type = content_type;
    req.headers["Content-Type"] = content_type;
    return send(req);
}

void HttpEngine::set_default_headers(const std::unordered_map<std::string, std::string>& headers) {
    default_headers_ = headers;
}

void HttpEngine::set_proxy(const std::string& host, int port) {
    proxy_host_ = host;
    proxy_port_ = port;
}

std::string HttpEngine::last_error() const {
    return error_buffer_;
}

HttpResponse HttpEngine::build_response(int code, const std::string& body,
                                        const std::unordered_map<std::string, std::string>& headers,
                                        long http_code, curl_off_t total_time_ms) {
    HttpResponse resp;
    resp.success = code == CURLE_OK;
    resp.body = body;
    resp.headers = headers;
    resp.duration_ms = std::chrono::milliseconds(total_time_ms);
    resp.status_code = http_code;
    
    return resp;
}

} // namespace otp::http