#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include <optional>
#include <functional>
#include <chrono>
#include <sys/socket.h>
#include <sys/un.h>

namespace otp::browser {

struct BrowserConfig {
    std::string user_agent;
    std::string viewport_width;
    std::string viewport_height;
    bool stealth = true;
    bool headless = false;
    std::string proxy_url;
};

struct BrowserProbeResult {
    std::string service;
    std::string url;
    bool success;
    std::string response;
    std::string error;
    std::chrono::system_clock::time_point timestamp;
    std::chrono::milliseconds duration_ms;
};

// Starts the browser sidecar process: writes config, forks the Playwright
// harness (which binds the socket at socket_path), and waits until the socket
// is connectable. Returns false if the harness fails to bind.
bool start_sidecar(const std::string& socket_path, const BrowserConfig& config);

// Stops the browser sidecar process: sends the "stop" method and waits for a
// confirmation reply. Returns false if the harness never answers.
bool stop_sidecar(const std::string& socket_path);

// Sends one JSON-RPC request over the socket and returns the raw reply bytes.
// The CLI logs both directions; the harness (browser engine) does not.
std::string rpc_send(const std::string& socket_path, const std::string& request_json);

// Minimal browser probe: send a single "goto(url)" RPC to the (already-started)
// harness and classify whether it navigated successfully. Returns the outcome
// as a BrowserProbeResult. The harness must be started (start_sidecar) first.
std::optional<BrowserProbeResult> probe_service(const std::string& socket_path,
                                                const std::string& service_name,
                                                const std::string& url);

// Absolute path to the Playwright harness script (src/browser/playwright_sidecar.py),
// where the CLI is normally run from.
const char* playwright_dir();

} // namespace otp::browser
