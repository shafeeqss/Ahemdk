#include "engine/preset.hpp"
#include "registry/service_registry.hpp"
#include <algorithm>
#include <filesystem>
#include <iostream>

namespace otp::engine {

PresetRegistry::PresetRegistry() = default;

Preset PresetRegistry::parse_preset(const nlohmann::json& j) {
    Preset p;
    p.name = j.value("name", "");
    p.target_site = j.value("target_site", j.value("site", p.name));
    p.url = j.value("url", "");
    p.phone = j.value("phone", "");
    p.message_template = j.value("message_template", "verify ur account");
    p.count = j.value("count", 200);
    p.delay_seconds = j.value("delay_seconds", 3);
    p.sender_rotation = j.value("sender_rotation", true);

    // Browser mode: presence of a "phases" array enables browser automation.
    if (j.contains("phases") && j["phases"].is_array()) {
        p.browser_mode = true;
        p.phases = j["phases"];
    }
    return p;
}

bool PresetRegistry::load(const std::string& dir_path) {
    presets_.clear();
    by_name_.clear();

    // Accept either a directory (looks for presets.json inside it) or a file path.
    std::string path = dir_path;
    if (std::filesystem::is_directory(dir_path)) {
        path = dir_path + "/presets.json";
    }

    std::ifstream in(path);
    if (!in.is_open()) {
        return false;
    }

    try {
        auto j = nlohmann::json::parse(in);
        if (j.is_array()) {
            for (const auto& item : j) {
                Preset p = parse_preset(item);
                if (!p.name.empty() && !p.url.empty()) {
                    presets_.push_back(p);
                    by_name_[p.name] = p;
                }
            }
        } else if (j.contains("presets")) {
            for (const auto& item : j.at("presets")) {
                Preset p = parse_preset(item);
                if (!p.name.empty() && !p.url.empty()) {
                    presets_.push_back(p);
                    by_name_[p.name] = p;
                }
            }
        } else {
            return false;
        }
    } catch (const nlohmann::json::exception&) {
        return false;
    }

    return !presets_.empty();
}

std::vector<Preset> PresetRegistry::all() const {
    return presets_;
}

std::optional<Preset> PresetRegistry::get(const std::string& name) const {
    auto it = by_name_.find(name);
    if (it != by_name_.end()) {
        return std::optional<Preset>(it->second);
    }
    // Debug: list all available names
    std::cerr << "[DEBUG] PresetRegistry::get(\"" << name << "\") not found. Available: ";
    bool first = true;
    for (const auto& [k, v] : by_name_) {
        if (!first) std::cerr << ", ";
        std::cerr << k;
        first = false;
    }
    std::cerr << "\n";
    return std::nullopt;
}

size_t PresetRegistry::count() const {
    return presets_.size();
}

} // namespace otp::engine
