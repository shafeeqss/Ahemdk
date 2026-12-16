#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include <optional>
#include <fstream>
#include <nlohmann/json.hpp>
#include "core/sms_provider.hpp"

namespace otp::registry {

struct ServiceEntry {
    std::string name;
    std::string url;
    std::string method;
    std::unordered_map<std::string, std::string> headers;
    std::unordered_map<std::string, std::string> body_template;
    std::string expected_success_pattern;
    bool requires_browser;
    bool suppress_auto_fields;
    // Per-entry template for the auto "phone" field ("" = use phone as-is).
    std::string national_template;
};

class ServiceRegistry {
public:
    ServiceRegistry();
    
    // Load service definitions from JSON file
    bool load(const std::string& path);
    
    // Load all services from a directory
    bool load_directory(const std::string& dir_path);
    
    // Get all services
    std::vector<ServiceEntry> get_all_services() const;

    // Get all services as ready-to-send core configs (name/url/method/headers/
    // body_template/expected_success_pattern/requires_browser/suppress_auto_fields/
    // national_template). Collapses the per-entry copy loop that every caller
    // used to hand-roll.
    std::vector<otp::core::ServiceConfig> get_all_configs() const;
    
    // Get service by name
    std::optional<ServiceEntry> get_service(const std::string& name) const;
    
    // Get services requiring browser
    std::vector<ServiceEntry> get_browser_services() const;
    
    // Get services for HTTP only
    std::vector<ServiceEntry> get_http_services() const;
    
    // Count total services
    size_t count() const;

private:
    std::vector<ServiceEntry> services_;
    std::unordered_map<std::string, ServiceEntry> by_name_;
    
    ServiceEntry parse_service(const nlohmann::json& j);
};

} // namespace otp::registry
