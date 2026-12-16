#include "cli/config.hpp"
#include <iostream>
#include <fstream>
#include <nlohmann/json.hpp>

namespace otp::cli {

std::optional<CliConfig> parse_args(int argc, char* argv[]) {
    CliConfig config;
    
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];

        // --phone is a bare flag (no value) followed by its value. Only consume
        // the next token as the value when it is a value, not another flag. A
        // following "--flow/--socket/..." must survive to be parsed; otherwise
        // the flag eats its own argument and the target config is lost.
        bool next_is_flag = [&]() {
            if (i + 1 >= argc) return true; // trailing flag, no value
            std::string nxt = argv[i + 1];
            return (!nxt.empty() && nxt[0] == '-' && nxt[1] == '-');
        }();
        if (arg == "--phone" && !next_is_flag) {
            config.phone = argv[++i];
        } else if (arg == "--sitepack" && i + 1 < argc) {
            config.sitepack_dir = argv[++i];
        } else if (arg == "--output" && i + 1 < argc) {
            config.output_path = argv[++i];
        } else if (arg == "--config" && i + 1 < argc) {
            config.config_path = argv[++i];
        } else if (arg == "--socket" && i + 1 < argc) {
            config.socket_path = argv[++i];
        } else if (arg == "--sms-endpoint" && i + 1 < argc) {
            config.sms_endpoint = argv[++i];
        } else if (arg == "--sms-auth" && i + 1 < argc) {
            config.sms_auth_token = argv[++i];
        } else if (arg == "--sms-count" && i + 1 < argc) {
            config.sms_count = std::stoi(argv[++i]);
        } else if (arg == "--sms-delay" && i + 1 < argc) {
            config.sms_delay = std::stoi(argv[++i]);
        } else if (arg == "--sms-only" || arg == "-s") {
            config.sms_only = true;
        } else if (arg == "--preset" && i + 1 < argc) {
            config.preset_name = argv[++i];
        } else if (arg == "--presets") {
            config.presets_all = true;
        } else if (arg == "--preset-dir" && i + 1 < argc) {
            config.preset_dir = argv[++i];
            std::cerr << "[CFG] preset_dir set to: " << config.preset_dir << "\n";
        } else if (arg == "--verbose" || arg == "-v") {
            config.verbose = true;
        } else if (arg == "--dry-run" || arg == "-n") {
            config.dry_run = true;
        } else if (arg == "--max" && i + 1 < argc) {
            config.max_concurrent = std::stoi(argv[++i]);
        } else if (arg == "--skip" && i + 1 < argc) {
            // Support comma-separated values: --skip Google,Facebook
            std::string val = argv[++i];
            size_t start = 0;
            while (true) {
                auto end = val.find(',', start);
                if (end == std::string::npos) {
                    if (!val.substr(start).empty())
                        config.skip_services.push_back(val.substr(start));
                    break;
                }
                config.skip_services.push_back(val.substr(start, end - start));
                start = end + 1;
            }
        } else if (arg == "--only" && i + 1 < argc) {
            // Support comma-separated values: --only Google,Facebook
            std::string val = argv[++i];
            size_t start = 0;
            while (true) {
                auto end = val.find(',', start);
                if (end == std::string::npos) {
                    if (!val.substr(start).empty())
                        config.only_services.push_back(val.substr(start));
                    break;
                }
                config.only_services.push_back(val.substr(start, end - start));
                start = end + 1;
            }
        } else if (arg == "--browser") {
            config.browser_mode = true;
        } else if (arg == "--bomb") {
            // TBomb-style bomb: optional phone value, e.g. `--bomb 15551234567`
            // or `--bomb --phone 15551234567` / config-file phone.
            config.bomb_mode = true;
            if (!next_is_flag) config.bomb_phone = argv[++i];
        } else if (arg == "--browser-delay" && i + 1 < argc) {
            config.browser_delay = std::stoi(argv[++i]);
        } else if (arg == "--ipc-log" && i + 1 < argc) {
            config.ipc_log = argv[++i];
        } else if (arg == "--screenshots" && i + 1 < argc) {
            config.screenshots_dir = argv[++i];
        } else if (arg == "--help" || arg == "-h") {
            print_help(argv[0]);
            return std::nullopt;
        }
    }
    
    // Load config from file if specified
    if (!config.config_path.empty()) {
        std::ifstream file(config.config_path);
        if (file.is_open()) {
            try {
                auto json = nlohmann::json::parse(file);
                if (json.contains("phone")) config.phone = json["phone"].get<std::string>();
                if (json.contains("sitepack_dir")) config.sitepack_dir = json["sitepack_dir"].get<std::string>();
                if (json.contains("output_path")) config.output_path = json["output_path"].get<std::string>();
                if (json.contains("verbose")) config.verbose = json["verbose"].get<bool>();
            } catch (const nlohmann::json::exception& e) {
                std::cerr << "Config JSON error: " << e.what() << '\n';
            }
        }
    }
    
    return config;
}

void print_help(const std::string& program_name) {
    std::cout << "Usage: " << program_name << " [options]\n";
    std::cout << "\nOptions:\n";
    std::cout << "  --phone <E.164>         Phone number to probe\n";
    std::cout << "  --sitepack <dir>        Site pack directory\n";
    std::cout << "  --output <file>         Output file path\n";
    std::cout << "  --config <file>         Configuration file\n";
    std::cout << "  --socket <path>         Browser socket path\n";
    std::cout << "  --sms-endpoint <url>    SMS API HTTP endpoint\n";
    std::cout << "  --sms-auth <token>      SMS API auth token\n";
    std::cout << "  --sms-count <n>         Number of SMS to send (default 200)\n";
    std::cout << "  --sms-delay <sec>       Delay between SMS sends (default 3)\n";
    std::cout << "  --sms-only, -s          SMS mode (no HTTP probe required)\n";
    std::cout << "  --preset <name>         Fire one preset's SMS batch (e.g. --preset tiktok)\n";
    std::cout << "  --presets               Fire every preset's SMS batch\n";
    std::cout << "  --preset-dir <dir>      Sitepack dir presets load from\n";
    std::cout << "  --verbose, -v           Verbose output\n";
    std::cout << "  --dry-run, -n           Dry run mode\n";
    std::cout << "  --max <n>               Max concurrent probes\n";
    std::cout << "  --skip <svc>            Skip service\n";
    std::cout << "  --only <svc>            Only probe this service\n";
    std::cout << "  --bomb [phone]          TBomb mode: flood any phone via every API\n";
    std::cout << "  --browser               Drive a form-gate site via the browser harness\n";
    std::cout << "  --browser-delay <sec>   Delay between preset runs in browser mode (default 15)\n";
    std::cout << "  --socket <path>         Unix socket for the harness\n";
    std::cout << "  --ipc-log <file>        Log both RPC directions\n";
    std::cout << "  --screenshots <dir>     Write phase screenshots\n";
    std::cout << "  --help, -h              Show this help\n";
}

void print_results(const std::vector<std::string>& lines) {
    for (const auto& line : lines) {
        std::cout << line << "\n";
    }
}

void print_summary(const std::string& summary) {
    std::cout << "\n" << summary << "\n";
}

} // namespace otp::cli
