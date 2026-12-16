#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include <optional>
#include <functional>
#include <memory>
#include "core/rate_limiter.hpp"
#include "core/response_parser.hpp"
#include "core/sms_engine.hpp"
#include "http/engine.hpp"
#include "browser/sidecar.hpp"
#include "browser/rpc.hpp"
#include "engine/preset.hpp"

namespace otp::engine {

// Service pair: (service name, signup url)
using ServicePair = std::pair<std::string, std::string>;

// A single step in a browser flow phase.
struct BrowserStep {
    std::string kind;   // click|fill|wait_for|expect_text|screenshot
    std::string selector;
    std::string value;
    std::string role;
    std::string name;
    std::vector<std::string> fallbacks;
    long timeout_ms = 0;
};

// A phase of the browser job, in order.
struct BrowserPhase {
    int id = 0;
    std::string name;
    std::string goto_url;   // optional: navigate here before this phase's steps
    std::vector<BrowserStep> steps;
};

// Classified outcome of a browser job.
struct BrowserJobResult {
    core::ResponseStatus status;
    std::string detail;
    std::vector<std::string> rpc_log_lines;   // both directions, JSON-RPC
    std::vector<std::string> screenshot_paths;
    std::chrono::milliseconds duration_ms;
};

struct ProbeResult {
    std::string service;
    std::string url;
    core::ResponseStatus status;
    int http_code;
    std::string response_body;
    std::string error_message;
    std::chrono::system_clock::time_point timestamp;
    std::chrono::milliseconds duration_ms;
    bool success = false;
    bool browser_probe;
};

class Dispatcher {
public:
    Dispatcher(const std::string& phone);

    // Probe a single service via HTTP
    std::optional<ProbeResult> probe_http(const std::string& service_name,
                                            const std::string& url,
                                            const std::unordered_map<std::string, std::string>& extra_headers = {});

    // Probe a single service via browser
    std::optional<ProbeResult> probe_browser(const std::string& service_name,
                                               const std::string& url,
                                               const std::string& socket_path);

    // Run all probes for a list of services
    std::vector<ProbeResult> run_all(const std::vector<std::pair<std::string, std::string>>& services,
                                       const std::string& socket_path = "");

    // Send SMS batch to target phone
    std::vector<core::SmsRecord> sms_batch(const std::vector<std::pair<std::string, std::string>>& services,
                                            int count = 200,
                                            int delay_seconds = 3,
                                            bool sender_rotation = true);

    // Send SMS batch using full ServiceConfig (preserves body_template, headers, suppress_auto_fields)
    std::vector<core::SmsRecord> sms_batch_full(const std::vector<core::ServiceConfig>& services,
                                                  int count = 200,
                                                  int delay_seconds = 3,
                                                  bool sender_rotation = true);

    // Fire one or more presets: each preset floods its target site(s) with SMS,
    // spaced by the user's desired delay between each preset's bundle.
    std::vector<core::SmsRecord> sms_batch_presets(const std::vector<std::pair<std::string, std::string>>& service_pairs,
                                                   const std::vector<const otp::engine::Preset*> presets,
                                                   int delay_seconds = 3,
                                                   const std::vector<std::string>& only_services = {},
                                                   int count_override = -1);

    // Get probe results summary
    std::string summary(const std::vector<ProbeResult>& results);

    // Get SMS batch summary
    std::string sms_summary(const std::vector<core::SmsRecord>& records) const;

    // Save SMS records to JSON file
    bool save_sms_records(const std::vector<core::SmsRecord>& records, const std::string& output_path);

    // Configure SMS provider
    void configure_sms_provider(const std::string& endpoint, const std::string& auth_token = "");

    // Forward suppress_auto_fields to the SMS engine
    void sms_engine_suppress_auto_fields(bool value);

    // Save probe records to JSON file
    bool save_records(const std::vector<ProbeResult>& results,
                    const std::string& output_path);

    // Save a single browser job result to JSON file
    bool save_browser_job(const BrowserJobResult& result, const std::string& output_path);

    // Get rate limiter state
    core::RateLimitState get_rate_state() const;

    // Drive ALL presets through the browser harness sequentially.
    // Launches the harness once, runs each preset's phases (with phone
    // substitution), waits `delay_seconds` between presets, then exits.
    // Returns per-preset outcomes.
    std::vector<BrowserJobResult> run_browser_presets(
        const std::vector<const Preset*>& presets,
        const std::string& socket_path,
        int delay_seconds,
        const std::string& ipc_log,
        const std::string& screenshots_dir);

private:
    std::string phone_;
    http::HttpEngine http_engine_;
    core::RateLimiter rate_limiter_;
    std::string socket_path_;
    std::unique_ptr<core::SmsEngine> sms_engine_;

    ProbeResult build_result(const std::string& service, const std::string& url,
                             const http::HttpResponse& resp, bool is_browser);
};

} // namespace otp::engine
