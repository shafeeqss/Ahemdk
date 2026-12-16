#include "registry/service_registry.hpp"
#include "core/sms_provider.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>

namespace otp::registry {

ServiceRegistry::ServiceRegistry() {}

bool ServiceRegistry::load(const std::string& path) {
    std::ifstream file(path);
    if (!file.is_open()) {
        std::cerr << "Failed to open: " << path << "\n";
        return false;
    }
    
    try {
        auto json = nlohmann::json::parse(file);
        if (json.is_array()) {
            for (const auto& item : json) {
                auto entry = parse_service(item);
                services_.push_back(entry);
                by_name_[entry.name] = entry;
            }
        }
    } catch (const std::exception& e) {
        std::cerr << "JSON parse error: " << e.what() << "\n";
        return false;
    }
    
    return true;
}

bool ServiceRegistry::load_directory(const std::string& dir_path) {
    std::error_code ec;
    auto iter = std::filesystem::directory_iterator(dir_path, ec);
    if (ec) {
        std::cerr << "Directory read error: " << dir_path << " — " << ec.message() << "\n";
        return false;
    }
    int loaded = 0;
    for (const auto& entry : iter) {
        if (entry.is_regular_file() && entry.path().extension() == ".json") {
            if (load(entry.path().string())) loaded++;
        }
    }
    std::cout << "Loaded " << loaded << " service(s) from: " << dir_path << "\n";
    return loaded > 0;
}

std::vector<otp::core::ServiceConfig> ServiceRegistry::get_all_configs() const {
    std::vector<otp::core::ServiceConfig> configs;
    configs.reserve(services_.size());
    for (const auto& svc : services_) {
        otp::core::ServiceConfig cfg;
        cfg.name = svc.name;
        cfg.url = svc.url;
        cfg.method = svc.method;
        cfg.headers = svc.headers;
        cfg.body_template = svc.body_template;
        cfg.expected_success_pattern = svc.expected_success_pattern;
        cfg.requires_browser = svc.requires_browser;
        cfg.suppress_auto_fields = svc.suppress_auto_fields;
        cfg.national_template = svc.national_template;
        configs.push_back(std::move(cfg));
    }
    return configs;
}

std::vector<ServiceEntry> ServiceRegistry::get_all_services() const {
    return services_;
}

std::optional<ServiceEntry> ServiceRegistry::get_service(const std::string& name) const {
    auto it = by_name_.find(name);
    if (it != by_name_.end()) return it->second;
    return std::nullopt;
}

std::vector<ServiceEntry> ServiceRegistry::get_browser_services() const {
    std::vector<ServiceEntry> result;
    for (const auto& s : services_) {
        if (s.requires_browser) result.push_back(s);
    }
    return result;
}

std::vector<ServiceEntry> ServiceRegistry::get_http_services() const {
    std::vector<ServiceEntry> result;
    for (const auto& s : services_) {
        if (!s.requires_browser) result.push_back(s);
    }
    return result;
}

size_t ServiceRegistry::count() const {
    return services_.size();
}

ServiceEntry ServiceRegistry::parse_service(const nlohmann::json& j) {
    ServiceEntry entry;
    entry.name = j.value("name", "");
    entry.url = j.value("url", "");
    entry.method = j.value("method", "POST");
    entry.requires_browser = j.value("requires_browser", false);
    
    if (j.contains("headers") && j["headers"].is_object()) {
        for (auto [k, v] : j["headers"].items()) {
            entry.headers[k] = v.get<std::string>();
        }
    }
    
    if (j.contains("body_template") && j["body_template"].is_object()) {
        for (auto [k, v] : j["body_template"].items()) {
            entry.body_template[k] = v.get<std::string>();
        }
    }
    
    entry.expected_success_pattern = j.value("expected_success_pattern", "");
    entry.suppress_auto_fields = j.value("suppress_auto_fields", false);
    entry.national_template = j.value("national_template", "");
    return entry;
}

} // namespace otp::registry
