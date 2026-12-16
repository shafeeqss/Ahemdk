#pragma once
#include <string>
#include <vector>
#include <optional>
#include <unordered_map>

namespace otp::proxy {

struct ProxyEntry {
    std::string host;
    int port;
    std::string username;
    std::string password;
    std::string type; // http, https, socks5
};

class ProxyManager {
public:
    ProxyManager();
    
    // Load proxy list from JSON
    bool load(const std::string& path);
    
    // Get next proxy (round-robin)
    std::optional<ProxyEntry> next();
    
    // Get proxy count
    size_t count() const;
    
    // Check if proxy rotation is enabled
    bool rotation_enabled() const;

private:
    std::vector<ProxyEntry> proxies_;
    size_t current_idx_ = 0;
    bool rotation_ = false;
};

} // namespace otp::proxy
