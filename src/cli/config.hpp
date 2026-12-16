#pragma once
#include <string>
#include <vector>
#include <optional>
#include <unordered_map>

namespace otp::cli {

struct CliConfig {
    std::string phone;
    std::string sitepack_dir;
    std::string output_path;
    std::string config_path;
    std::string socket_path;
    std::string sms_endpoint;
    std::string sms_auth_token;
    bool sms_only = false;
    bool verbose = false;
    bool dry_run = false;
    int max_concurrent = 5;
    int sms_count = 200;
    int sms_delay = 3;
    std::vector<std::string> skip_services;
    std::vector<std::string> only_services;
    std::string preset_name;      // fire a single preset: --preset tiktok
    bool presets_all = false;     // fire every preset: --presets
    std::string preset_dir;       // sitepack dir presets load from

    // TBomb-style bomb mode: flood any phone with SMS across every API in the
    // registry. `--bomb <phone>` or `--bomb` (falls back to --phone/config).
    bool bomb_mode = false;
    std::string bomb_phone;

    // STEP-0 browser job: drive a form-gate site through the browser harness
    // (playwright_sidecar.py) over a Unix socket, per a flow JSON file.
    bool browser_mode = false;
    int browser_delay = 15;       // delay (seconds) between preset runs in browser mode
    std::string ipc_log;          // logs both RPC directions
    std::string screenshots_dir;  // logs/flow/step0
};

// Parse CLI arguments
std::optional<CliConfig> parse_args(int argc, char* argv[]);

// Print help
void print_help(const std::string& program_name);

// Print probe results
void print_results(const std::vector<std::string>& lines);

// Print summary
void print_summary(const std::string& summary);

} // namespace otp::cli
