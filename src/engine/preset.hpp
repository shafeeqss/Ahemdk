#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include <optional>
#include <fstream>
#include "nlohmann/json.hpp"

namespace otp::engine {

// A preset: one ready-to-fire SMS-batch bundle for a target site.
// Auto-typed phone + "verify ur account" template + sender rotation + staggered delay.
struct Preset {
    std::string name;          // e.g. "tiktok"
    std::string target_site;   // e.g. "TikTok"
    std::string url;           // signup endpoint to flood
    std::string phone;         // target NANP number (E.164)
    std::string message_template; // body template, e.g. "verify ur account"
    int count = 200;           // messages to send per target
    int delay_seconds = 3;     // staggered delay between sends
    bool sender_rotation = true; // unique sender number per message

    // Browser-mode fields (populated when phases array is present in JSON).
    bool browser_mode = false;
    nlohmann::json phases;     // raw JSON phases array for browser flow
};

// Loads presets from sitepack dirs (one preset per target site).
class PresetRegistry {
public:
    PresetRegistry();

    // Load presets from a directory of sitepack JSON files
    bool load(const std::string& dir_path);

    // Get all presets
    std::vector<Preset> all() const;

    // Get a preset by name
    std::optional<Preset> get(const std::string& name) const;

    // Count presets
    size_t count() const;

private:
    std::vector<Preset> presets_;
    std::unordered_map<std::string, Preset> by_name_;

    Preset parse_preset(const nlohmann::json& j);
};

} // namespace otp::engine
