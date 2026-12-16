#include "engine/dispatcher.hpp"
#include "engine/preset.hpp"
#include "registry/service_registry.hpp"
#include "core/nanp_validation.hpp"
#include "core/response_parser.hpp"
#include "core/synthetic_persona.hpp"
#include "browser/rpc.hpp"
#include "browser/sidecar.hpp"
#include "cli/output.hpp"
#include <nlohmann/json.hpp>
#include <fstream>
#include <sstream>
#include <algorithm>
#include <random>
#include <cctype>
#include <iostream>
#include <thread>
#include <chrono>
#include <sys/stat.h>
#include <unistd.h>

namespace otp::engine {
using Preset = otp::engine::Preset;

Dispatcher::Dispatcher(const std::string& phone) : phone_(phone), sms_engine_(std::make_unique<core::SmsEngine>(phone)) {}

std::optional<ProbeResult> Dispatcher::probe_http(const std::string& service_name,
                                                  const std::string& url,
                                                  const std::unordered_map<std::string, std::string>& extra_headers) {
    auto start = std::chrono::system_clock::now();

    // Check rate limit
    auto delay = rate_limiter_.should_allow(phone_, "127.0.0.1");
    if (delay) {
        std::this_thread::sleep_for(*delay);
    }

    // Build request
    http::HttpRequest req;
    req.method = "POST";
    req.url = url;
    req.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
    req.headers["Content-Type"] = "application/json";

    // Add extra headers
    for (const auto& [k, v] : extra_headers) {
        req.headers[k] = v;
    }

    // Build JSON body with phone number
    std::ostringstream body;
    body << "{\"phone\":\"" << phone_ << "\",\"email\":\"YOUR_EMAIL\"}";
    req.body = body.str();

    // Send request
    auto resp = http_engine_.send(req);
    if (!resp) {
        ProbeResult result;
        result.service = service_name;
        result.url = url;
        result.status = core::ResponseStatus::API_ERROR;
        result.http_code = 0;
        result.error_message = "HTTP engine failed";
        result.timestamp = start;
        result.duration_ms = std::chrono::milliseconds(0);
        result.browser_probe = false;
        return result;
    }

    // Parse response
    std::unordered_map<std::string, std::string> hdrs;
    for (const auto& [k, v] : resp->headers) {
        hdrs[k] = v;
    }
    auto status = core::parse_response(resp->body, resp->status_code, hdrs);

    ProbeResult result = build_result(service_name, url, *resp, false);
    result.status = status;

    // Record request
    rate_limiter_.record_request(phone_, "127.0.0.1");

    return result;
}

std::optional<ProbeResult> Dispatcher::probe_browser(const std::string& service_name,
                                                     const std::string& url,
                                                     const std::string& socket_path) {
    auto start = std::chrono::system_clock::now();

    auto result = browser::probe_service(socket_path, service_name, url);
    if (!result) {
        ProbeResult r;
        r.service = service_name;
        r.url = url;
        r.status = core::ResponseStatus::API_ERROR;
        r.error_message = "Browser sidecar failed";
        r.timestamp = start;
        r.duration_ms = std::chrono::milliseconds(0);
        r.browser_probe = true;
        return r;
    }

    ProbeResult r;
    r.service = service_name;
    r.url = url;
    r.success = result->success;
    r.response_body = result->response;
    r.error_message = result->error;
    r.timestamp = start;
    r.duration_ms = result->duration_ms;
    r.browser_probe = true;
    return r;
}

std::vector<ProbeResult> Dispatcher::run_all(const std::vector<std::pair<std::string, std::string>>& services,
                                             const std::string& socket_path) {
    std::vector<ProbeResult> results;

    // Randomize order for better stealth
    std::vector<std::pair<std::string, std::string>> shuffled = services;
    std::random_device rd;
    std::mt19937 gen(rd());
    std::shuffle(shuffled.begin(), shuffled.end(), gen);

    for (const auto& [name, url] : shuffled) {
        auto result = probe_http(name, url);
        if (result) {
            results.push_back(*result);
        }

        // Jitter delay between requests
        std::uniform_int_distribution<int> jitter(200, 5000);
        std::this_thread::sleep_for(std::chrono::milliseconds(jitter(gen)));
    }

    return results;
}

std::vector<core::SmsRecord> Dispatcher::sms_batch(const std::vector<std::pair<std::string, std::string>>& services,
                                                   int count,
                                                   int delay_seconds,
                                                   bool sender_rotation) {
    if (!sms_engine_) {
        sms_engine_ = std::make_unique<core::SmsEngine>(phone_);
    }
    // Convert pair<string,string> (name, url) to ServiceConfig
    std::vector<core::ServiceConfig> configs;
    configs.reserve(services.size());
    for (const auto& [name, url] : services) {
        core::ServiceConfig cfg;
        cfg.name = name;
        cfg.url = url;
        cfg.method = "POST";
        configs.push_back(cfg);
    }

    return sms_engine_->send_batch(configs, count, delay_seconds, sender_rotation);
}

std::vector<core::SmsRecord> Dispatcher::sms_batch_full(const std::vector<core::ServiceConfig>& services,
                                                         int count,
                                                         int delay_seconds,
                                                         bool sender_rotation) {
    if (!sms_engine_) {
        sms_engine_ = std::make_unique<core::SmsEngine>(phone_);
    }
    return sms_engine_->send_batch(services, count, delay_seconds, sender_rotation);
}

std::vector<core::SmsRecord> Dispatcher::sms_batch_presets(const std::vector<ServicePair>& service_pairs,
                                                           const std::vector<const Preset*> presets,
                                                           int delay_seconds,
                                                           const std::vector<std::string>& only_services,
                                                           int count_override) {
    std::vector<core::SmsRecord> records;
    std::vector<otp::engine::Preset> fired;
    for (const auto* p : presets) {
        // Skip preset if --only is set and target not in the list
        if (!only_services.empty() &&
            std::find(only_services.begin(), only_services.end(), p->target_site) == only_services.end()) {
            std::cerr << "[DEBUG] sms_batch_presets: skipping preset \"" << p->target_site
                      << "\" (not in --only list)\n";
            continue;
        }
        // Filter service_pairs to only those matching this preset's target site
        std::vector<ServicePair> matched;
        for (const auto& sp : service_pairs) {
            if (sp.first == p->target_site) {
                matched.push_back(sp);
            }
        }
        // If no exact match, use the preset's own URL as a single-entry fallback
        if (matched.empty()) {
            matched.push_back({p->target_site, p->url});
        }

        if (sms_engine_) sms_engine_->set_message_template(p->message_template);
        int send_count = (count_override > 0) ? count_override : p->count;
        std::cerr << "[DEBUG] sms_batch_presets: calling sms_batch for \"" << p->target_site << "\" count=" << send_count << " delay=" << delay_seconds << " matched.size=" << matched.size() << "\n";
        auto recs = sms_batch(matched, send_count, delay_seconds, p->sender_rotation);
        std::cerr << "[DEBUG] sms_batch_presets: sms_batch returned recs.size=" << recs.size() << "\n";
        for (auto& r : recs) {
            r.service = p->target_site; // headline target for the preset
            records.push_back(r);
        }
        fired.push_back(*p);
    }
    return records;
}

void Dispatcher::configure_sms_provider(const std::string& endpoint, const std::string& auth_token) {
    if (!sms_engine_) {
        sms_engine_ = std::make_unique<core::SmsEngine>(phone_);
    }
    sms_engine_->configure_provider(endpoint, auth_token);
}

void Dispatcher::sms_engine_suppress_auto_fields(bool value) {
    if (!sms_engine_) {
        sms_engine_ = std::make_unique<core::SmsEngine>(phone_);
    }
    sms_engine_->set_suppress_auto_fields(value);
}

std::string Dispatcher::sms_summary(const std::vector<core::SmsRecord>& records) const {
    if (!sms_engine_) return "No SMS engine initialized";
    return sms_engine_->summary(records);
}

bool Dispatcher::save_sms_records(const std::vector<core::SmsRecord>& records, const std::string& output_path) {
    if (!sms_engine_) return false;
    return sms_engine_->save_records(records, output_path);
}

std::string Dispatcher::summary(const std::vector<ProbeResult>& results) {
    int success = 0, rate_limited = 0, api_error = 0, invalid = 0;
    for (const auto& r : results) {
        switch (r.status) {
            case core::ResponseStatus::SUCCESS: success++; break;
            case core::ResponseStatus::RATE_LIMITED: rate_limited++; break;
            case core::ResponseStatus::API_ERROR: api_error++; break;
            case core::ResponseStatus::INVALID_NUMBER: invalid++; break;
            default: break;
        }
    }

    std::ostringstream ss;
    ss << "Probe Summary:\n";
    ss << "  Total: " << results.size() << "\n";
    ss << "  Success: " << success << "\n";
    ss << "  Rate Limited: " << rate_limited << "\n";
    ss << "  API Error: " << api_error << "\n";
    ss << "  Invalid Number: " << invalid << "\n";
    return ss.str();
}

bool Dispatcher::save_records(const std::vector<ProbeResult>& results,
                             const std::string& output_path) {
    std::ofstream out(output_path);
    if (!out.is_open()) return false;

    out << "[\n";
    for (size_t i = 0; i < results.size(); ++i) {
        const auto& r = results[i];
        out << "  {\n";
        out << "    \"service\": \"" << r.service << "\",\n";
        out << "    \"url\": \"" << r.url << "\",\n";
        out << "    \"status\": \"" << (r.status == core::ResponseStatus::SUCCESS ? "success" :
                                          r.status == core::ResponseStatus::RATE_LIMITED ? "rate_limited" :
                                          r.status == core::ResponseStatus::API_ERROR ? "api_error" :
                                          r.status == core::ResponseStatus::INVALID_NUMBER ? "invalid" : "unknown") << "\",\n";
        out << "    \"http_code\": " << r.http_code << ",\n";
        out << "    \"response\": \"" << r.response_body << "\",\n";
        out << "    \"error\": \"" << r.error_message << "\",\n";
        out << "    \"duration_ms\": " << r.duration_ms.count() << "\n";
        out << "  }" << (i + 1 < results.size() ? "," : "") << "\n";
    }
    out << "]\n";
    out.close();
    return true;
}

bool Dispatcher::save_browser_job(const BrowserJobResult& result,
                                  const std::string& output_path) {
    std::ofstream out(output_path);
    if (!out.is_open()) return false;

    auto status = [](core::ResponseStatus s) -> std::string {
        switch (s) {
            case core::ResponseStatus::SUCCESS:        return "success";
            case core::ResponseStatus::ALREADY_SENT:   return "already_sent";
            case core::ResponseStatus::RATE_LIMITED:   return "rate_limited";
            case core::ResponseStatus::VOIP_REJECTED:  return "voip_rejected";
            case core::ResponseStatus::CAPTCHA:        return "captcha";
            case core::ResponseStatus::BROKEN:         return "broken";
            default:                                   return "unknown";
        }
    };

    out << "{\n";
    out << "  \"status\": \"" << status(result.status) << "\",\n";
    out << "  \"detail\": \"" << result.detail << "\",\n";
    out << "  \"duration_ms\": " << result.duration_ms.count() << ",\n";
    out << "  \"screenshots\": [";
    for (size_t i = 0; i < result.screenshot_paths.size(); ++i)
        out << "\"" << result.screenshot_paths[i] << "\"" << (i + 1 < result.screenshot_paths.size() ? ", " : "");
    out << "],\n";
    out << "  \"rpc_log_lines\": " << result.rpc_log_lines.size() << "\n";
    out << "}\n";
    out.close();
    return true;
}

core::RateLimitState Dispatcher::get_rate_state() const {
    return rate_limiter_.get_state(phone_);
}

ProbeResult Dispatcher::build_result(const std::string& service, const std::string& url,
                                     const http::HttpResponse& resp, bool is_browser) {
    ProbeResult r;
    r.service = service;
    r.url = url;
    r.http_code = resp.status_code;
    r.response_body = resp.body;
    r.duration_ms = resp.duration_ms;
    r.timestamp = std::chrono::system_clock::now();
    r.browser_probe = is_browser;

    std::unordered_map<std::string, std::string> hdrs;
    for (const auto& [k, v] : resp.headers) hdrs[k] = v;
    r.status = core::parse_response(resp.body, resp.status_code, hdrs);

    auto err = core::extract_error(resp.body);
    if (err) r.error_message = *err;

    return r;
}

std::vector<BrowserJobResult> Dispatcher::run_browser_presets(
    const std::vector<const Preset*>& presets,
    const std::string& socket_path,
    int delay_seconds,
    const std::string& ipc_log,
    const std::string& screenshots_dir) {

    std::vector<BrowserJobResult> results;
    auto job_start = std::chrono::system_clock::now();

    // Ensure IPC log and screenshot dirs exist.
    auto ensure_parent = [](const std::string& path) {
        auto slash = path.find_last_of('/');
        if (slash != std::string::npos && slash > 0) {
            mkdir(path.substr(0, slash).c_str(), 0755);
        }
    };
    ensure_parent(ipc_log);

    // Start the harness once — all presets share the same browser session.
    otp::browser::BrowserConfig bc;
    bc.user_agent = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36";
    bc.viewport_width = "1366";
    bc.viewport_height = "768";
    bc.stealth = true;
    bc.headless = false;
    bc.proxy_url = "";
    bool harness_up = otp::browser::start_sidecar(socket_path, bc);
    if (!harness_up) {
        BrowserJobResult fail;
        fail.status = core::ResponseStatus::BROKEN;
        fail.detail = "harness failed to bind socket";
        results.push_back(fail);
        return results;
    }

    // One synthetic persona per run: name/email stay consistent across every
    // field of a single signup form.
    auto persona = core::generate_persona(phone_);
    std::string national_phone = phone_;
    if (!national_phone.empty() && national_phone[0] == '+')
        national_phone.erase(0, 1);
    std::uniform_int_distribution<int> zip_dist(1000, 99999);
    std::mt19937 zip_gen{std::random_device{}()};
    std::string zip_code = std::to_string(zip_dist(zip_gen));

    const std::unordered_map<std::string, std::string> template_values = {
        {"{{PHONE}}",    phone_},
        {"{{NATIONAL}}", national_phone},
        {"{{NAME}}",     persona.first_name + " " + persona.last_name},
        {"{{EMAIL}}",    persona.email},
        {"{{ZIP}}",      zip_code},
    };

    // Substitute template tokens ({{PHONE}}, {{NATIONAL}}, {{NAME}}, {{EMAIL}},
    // {{ZIP}}) anywhere in a JSON value tree.
    std::function<void(nlohmann::json&)> substitute_templates = [&](nlohmann::json& j) {
        if (j.is_string()) {
            std::string s = j.get<std::string>();
            bool changed = false;
            for (const auto& [token, value] : template_values) {
                size_t pos;
                while ((pos = s.find(token)) != std::string::npos) {
                    s.replace(pos, token.size(), value);
                    changed = true;
                }
            }
            if (changed) j = s;
        } else if (j.is_array()) {
            for (auto& elem : j) substitute_templates(elem);
        } else if (j.is_object()) {
            for (auto& [key, val] : j.items()) substitute_templates(val);
        }
    };

    // Derive a fill value from a selector when the preset leaves it empty.
    // This is what makes the 52 landing-page presets actually deliver: their
    // FILL steps carry selectors but no values, so without this the browser
    // submits empty forms and no SMS ever arrives.
    auto fill_value_for_selector = [&](const std::string& selector) -> std::string {
        std::string s = selector;
        std::transform(s.begin(), s.end(), s.begin(), ::tolower);
        if (s.find("phone") != std::string::npos || s.find("tel") != std::string::npos)
            return national_phone;
        if (s.find("email") != std::string::npos)
            return persona.email;
        if (s.find("zip") != std::string::npos || s.find("postal") != std::string::npos)
            return zip_code;
        if (s.find("name") != std::string::npos)
            return persona.first_name + " " + persona.last_name;
        return national_phone; // last resort: the phone number
    };

    // Helper: execute a vector of BrowserPhase over the running harness.
    auto run_phases = [&](const std::vector<BrowserPhase>& phases,
                          const std::string& preset_name,
                          int preset_id) -> BrowserJobResult {
        BrowserJobResult res;
        res.rpc_log_lines.clear();
        res.screenshot_paths.clear();
        core::ResponseStatus status = core::ResponseStatus::UNKNOWN;
        std::string detail;
        long long total_ms = 0;
        int phase_index = 0;

        auto log_line = [&](const std::string& dir, const std::string& line) {
            std::ostringstream ss;
            ss << "[" << preset_name << "] " << dir << ": " << line;
            res.rpc_log_lines.push_back(ss.str());
            std::ofstream out(ipc_log, std::ios::app);
            if (out.is_open()) out << ss.str() << "\n";
        };

        for (auto& phase : phases) {
            // Phase-level goto
            if (!phase.goto_url.empty()) {
                nlohmann::json goto_req = {
                    {"jsonrpc", "2.0"}, {"method", "goto"},
                    {"params", nlohmann::json{{"url", phase.goto_url}}},
                    {"id", phase_index},
                };
                std::string reply = otp::browser::rpc_send(socket_path, goto_req.dump());
                log_line(">>", goto_req.dump());
                log_line("<<", reply);
            }

            for (auto& step : phase.steps) {
                std::string method = step.kind;
                if (step.kind == "wait_for") method = "click";
                else if (step.kind == "expect_text") method = "confirm";
                else if (step.kind == "screenshot") method = "screenshot";

                nlohmann::json params;
                if (step.kind == "click") {
                    params["role"] = step.role;
                    params["name"] = step.name;
                    params["fallbacks"] = step.fallbacks;
                } else if (step.kind == "fill") {
                    params["selector"] = step.selector;
                    params["value"] = step.value;
                } else if (step.kind == "wait_for") {
                    params["selector"] = step.selector;
                    params["fallbacks"] = step.fallbacks;
                    params["timeout_ms"] = step.timeout_ms;
                } else if (step.kind == "confirm" || step.kind == "expect_text") {
                    params["regex"] = step.selector;
                    params["timeout_ms"] = step.timeout_ms;
                } else if (step.kind == "screenshot") {
                    params["path"] = screenshots_dir + "/" + std::to_string(preset_id) + "_" + std::to_string(phase.id) + ".png";
                }

                nlohmann::json req = {
                    {"jsonrpc", "2.0"}, {"method", method},
                    {"params", params}, {"id", phase_index},
                };
                std::string reply = otp::browser::rpc_send(socket_path, req.dump());
                log_line(">>", req.dump());
                log_line("<<", reply);

                if (reply.find("\"status\":\"error\"") != std::string::npos) {
                    status = core::ResponseStatus::BROKEN;
                    detail = "rpc error at phase " + std::to_string(phase.id);
                    break;
                }
                if (step.kind == "confirm" || step.kind == "expect_text") {
                    if (reply.find("\"confirmed\":true") != std::string::npos) {
                        status = core::ResponseStatus::SUCCESS;
                        detail = "phase " + std::to_string(phase.id) + " confirmed";
                    } else {
                        status = core::ResponseStatus::ALREADY_SENT;
                        detail = "phase " + std::to_string(phase.id) + " not confirmed";
                    }
                } else if (step.kind == "screenshot") {
                    auto p1 = reply.find('"', reply.find("\"path\"") + 7);
                    auto p2 = reply.find('"', p1 + 1);
                    if (p1 != std::string::npos && p2 != std::string::npos)
                        res.screenshot_paths.push_back(reply.substr(p1 + 1, p2 - p1 - 1));
                }
            }

            // Per-phase screenshot
            {
                nlohmann::json shot_req = {
                    {"jsonrpc", "2.0"}, {"method", "screenshot"},
                    {"params", nlohmann::json{
                        {"path", screenshots_dir + "/" + std::to_string(preset_id) + "_" + std::to_string(phase.id) + "_phase.png"}
                    }},
                    {"id", phase_index},
                };
                std::string reply = otp::browser::rpc_send(socket_path, shot_req.dump());
                auto p1 = reply.find('"', reply.find("\"path\"") + 7);
                auto p2 = reply.find('"', p1 + 1);
                if (p1 != std::string::npos && p2 != std::string::npos)
                    res.screenshot_paths.push_back(reply.substr(p1 + 1, p2 - p1 - 1));
            }

            if (status == core::ResponseStatus::SUCCESS || status == core::ResponseStatus::BROKEN)
                break;
            ++phase_index;
        }

        auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::system_clock::now() - job_start);
        res.status = status;
        res.detail = detail.empty() ? ("preset \"" + preset_name + "\" completed") : detail;
        res.duration_ms = elapsed;
        return res;
    };

    // Iterate presets.
    for (size_t i = 0; i < presets.size(); ++i) {
        const Preset* p = presets[i];
        std::cout << "\n--- Preset " << (i + 1) << "/" << presets.size()
                  << ": " << p->name << " (" << p->target_site << ") ---\n";

        // Build phases from the preset's JSON, substituting template tokens.
        std::vector<BrowserPhase> phases;
        nlohmann::json phases_json = p->phases;
        // Deep-copy so substitution doesn't mutate the registry.
        substitute_templates(phases_json);

        if (phases_json.is_array()) {
            for (auto& phase_j : phases_json) {
                BrowserPhase bp;
                bp.id = phase_j.value("id", 0);
                bp.name = phase_j.value("name", "");
                if (phase_j.contains("goto"))
                    bp.goto_url = phase_j["goto"].get<std::string>();
                if (phase_j.contains("steps")) {
                    for (auto& step_j : phase_j["steps"].get<nlohmann::json::array_t>()) {
                        BrowserStep bs;
                        if (step_j.contains("click")) {
                            auto& c = step_j["click"];
                            bs.kind = "click";
                            bs.role = c.value("role", "");
                            bs.name = c.value("name", "");
                            if (c.contains("fallbacks"))
                                bs.fallbacks = c["fallbacks"].get<std::vector<std::string>>();
                            bs.timeout_ms = c.value("timeout_ms", 0L);
                        } else if (step_j.contains("fill")) {
                            auto& c = step_j["fill"];
                            bs.kind = "fill";
                            bs.selector = c.value("selector", "");
                            bs.value = c.value("value", "");
                            if (bs.value.empty())
                                bs.value = fill_value_for_selector(bs.selector);
                            bs.timeout_ms = c.value("timeout_ms", 0L);
                        } else if (step_j.contains("wait_for")) {
                            auto& c = step_j["wait_for"];
                            bs.kind = "wait_for";
                            bs.selector = c.value("selector", "");
                            if (c.contains("fallbacks"))
                                bs.fallbacks = c["fallbacks"].get<std::vector<std::string>>();
                            bs.timeout_ms = c.value("timeout_ms", 0L);
                        } else if (step_j.contains("expect_text")) {
                            auto& c = step_j["expect_text"];
                            bs.kind = "expect_text";
                            bs.selector = c.value("regex", "");
                            bs.timeout_ms = c.value("timeout_ms", 0L);
                        } else {
                            bs.kind = step_j.value("kind", "");
                            bs.role = step_j.value("role", "");
                            bs.selector = step_j.value("selector", "");
                            bs.value = step_j.value("value", "");
                        }
                        bp.steps.push_back(bs);
                    }
                }
                phases.push_back(bp);
            }
        }

        if (phases.empty()) {
            BrowserJobResult empty;
            empty.status = core::ResponseStatus::BROKEN;
            empty.detail = "preset \"" + p->name + "\" has no phases";
            results.push_back(empty);
            std::cout << "  SKIP: no phases\n";
            if (i + 1 < presets.size())
                std::this_thread::sleep_for(std::chrono::seconds(delay_seconds));
            continue;
        }

        BrowserJobResult result = run_phases(phases, p->name, static_cast<int>(i + 1));
        results.push_back(result);

        std::cout << "  Outcome: " << otp::cli::status_name(result.status)
                  << " — " << result.detail << "\n";

        // Delay between presets (not after the last one).
        if (i + 1 < presets.size()) {
            std::cout << "  Waiting " << delay_seconds << "s ...\n";
            std::this_thread::sleep_for(std::chrono::seconds(delay_seconds));
        }
    }

    // Stop the harness.
    otp::browser::stop_sidecar(socket_path);

    // Summary line.
    int success = 0, failed = 0;
    for (const auto& r : results) {
        if (r.status == core::ResponseStatus::SUCCESS) success++;
        else failed++;
    }
    std::cout << "\n=== BROWSER PRESETS COMPLETE ===\n";
    std::cout << "Total: " << results.size() << "  Success: " << success
              << "  Failed: " << failed << "\n";

    return results;
}

} // namespace otp::engine
