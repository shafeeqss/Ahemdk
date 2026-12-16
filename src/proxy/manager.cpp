#include "proxy/manager.hpp"
#include <fstream>
#include <nlohmann/json.hpp>
#include <random>

namespace otp::proxy {

ProxyManager::ProxyManager() : current_idx_(0), rotation_(false) {}

bool ProxyManager::load(const std::string& path) {
    std::ifstream file(path);
    if (!file.is_open()) return false;
    
    try {
        auto json = nlohmann::json::parse(file);
        if (json.contains("proxies")) {
            rotation_ = json.value("rotation", false);
            for (const auto& p : json["proxies"]) {
                ProxyEntry entry;
                entry.host = p.value("host", "");
                entry.port = p.value("port", 8080);
                entry.username = p.value("username", "");
                entry.password = p.value("password", "");
                entry.type = p.value("type", "http");
                proxies_.push_back(entry);
            }
        }
    } catch (...) {
        return false;
    }
    
    return !proxies_.empty();
}

std::optional<ProxyEntry> ProxyManager::next() {
    if (proxies_.empty()) return std::nullopt;
    
    if (rotation_) {
        std::random_device rd;
        std::mt19937 gen(rd());
        std::uniform_int_distribution<size_t> dist(0, proxies_.size() - 1);
        current_idx_ = dist(gen);
    }
    
    return proxies_[current_idx_];
}

size_t ProxyManager::count() const {
    return proxies_.size();
}

bool ProxyManager::rotation_enabled() const {
    return rotation_;
}

} // namespace otp::proxy
