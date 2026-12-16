#include "core/sms_engine.hpp"
#include <fstream>
#include <sstream>
#include <iostream>
#include <thread>
#include <random>
#include <iomanip>
#include <algorithm>

namespace otp::core {

SmsEngine::SmsEngine(const std::string& phone) : phone_(phone) {
    provider_ = std::make_unique<GenericSmsProvider>();
    message_template_ = "verify ur account";
}

void SmsEngine::configure_provider(const std::string& endpoint,
                                    const std::string& auth_token,
                                    const std::string& content_type) {
    if (auto* generic = dynamic_cast<GenericSmsProvider*>(provider_.get())) {
        generic->configure(endpoint, auth_token, content_type);
    }
}

std::string SmsEngine::generate_message(const std::string& service_name, const std::string& code) {
    // Emit the configured spam body template ("verify ur account"), substituting {{phone}}
    std::string body = message_template_;
    if (body.find("{{phone}}") != std::string::npos) {
        std::string out;
        out.reserve(body.size() + phone_.size());
        size_t pos = 0;
        size_t cur = 0;
        while ((pos = body.find("{{phone}}", cur)) != std::string::npos) {
            out += body.substr(cur, pos - cur);
            out += phone_;
            cur = pos + 9;
        }
        out += body.substr(cur);
        body = std::move(out);
    }
    return body;
}

std::optional<SmsRecord> SmsEngine::send_single(const std::string& service_name,
                                                  const ServiceConfig& service,
                                                  const std::string& code,
                                                  const std::string& sender) {
    auto start = std::chrono::system_clock::now();
    
    // Rate limit check
    auto delay = rate_limiter_.should_allow(phone_, "127.0.0.1");
    if (delay) {
        std::this_thread::sleep_for(*delay);
    }
    
    // Send SMS via service config
    auto result = provider_->send(service, phone_, code, sender);
    
    auto end = std::chrono::system_clock::now();
    
    SmsRecord record;
    record.service = service_name;
    record.phone = phone_;
    record.code = code;
    record.message = generate_message(service_name, code);
    record.sender = sender;
    record.success = result ? result->success : false;
    record.http_code = result ? result->http_code : 0;
    record.error = result ? result->error : "Provider unavailable";
    record.timestamp = start;
    record.duration_ms = std::chrono::duration_cast<std::chrono::milliseconds>(end - start);
    
    // Record for rate limiting
    rate_limiter_.record_request(phone_, "127.0.0.1");
    
    return record;
}

std::vector<SmsRecord> SmsEngine::send_batch(const std::vector<ServiceConfig>& services,
                                               int count,
                                               int delay_seconds,
                                               bool sender_rotation) {
    std::vector<SmsRecord> records;
    
    // Shuffle services for variety
    std::vector<ServiceConfig> shuffled = services;
    std::random_device rd;
    std::mt19937 gen(rd());
    std::shuffle(shuffled.begin(), shuffled.end(), gen);
    
    // Generate random codes and unique sender numbers for each message
    std::vector<std::string> codes;
    std::vector<std::string> senders;
    std::uniform_int_distribution<int> area_dist(200, 999);
    std::uniform_int_distribution<int> prefix_dist(200, 999);
    std::uniform_int_distribution<int> suffix_dist(1000, 9999);
    for (int i = 0; i < count; i++) {
        codes.push_back(SmsTemplateRegistry::random_code(6));
        senders.push_back("+" + std::to_string(area_dist(gen)) + 
                         std::to_string(prefix_dist(gen)) + "-" + 
                         std::to_string(suffix_dist(gen)));
    }
    
    // Send messages
    if (shuffled.empty()) {
        std::cout << "No services available\n";
        return records;
    }
    
    std::vector<size_t> service_indices(shuffled.size());
    std::iota(service_indices.begin(), service_indices.end(), 0);
    std::random_device rd2;
    std::mt19937 gen2(rd2());
    std::shuffle(service_indices.begin(), service_indices.end(), gen2);
    
    std::cerr << "[DEBUG] send_batch: count=" << count << " services=" << shuffled.size() << "\n";
    for (int i = 0; i < count; i++) {
        std::cerr << "[DEBUG] send_batch: i=" << i << "/" << count << "\n";
        // Pick a service from the shuffled list
        size_t service_idx = service_indices[i % shuffled.size()];
        const auto& service = shuffled[service_idx];
        
        // Generate message
        std::string code = codes[i];
        
        // Send SMS via service config with unique sender
        auto record = send_single(service.name, service, code, senders[i]);
        if (record) {
            records.push_back(*record);
            
            // Print progress
            std::cout << "\r[" << (i + 1) << "/" << count << "] " 
                      << service.name << ": " << code;
        } else {
            records.push_back({});
            records.back().service = service.name;
            records.back().phone = phone_;
            records.back().code = code;
            records.back().message = generate_message(service.name, code);
            records.back().sender = senders[i];
            records.back().success = false;
            records.back().error = "SMS provider not configured";
            records.back().timestamp = std::chrono::system_clock::now();
        }
        
        // Random delay between 0 and delay_seconds seconds
        if (i + 1 < count) {
            std::uniform_int_distribution<int> delay_dist(0, delay_seconds);
            std::this_thread::sleep_for(std::chrono::seconds(delay_dist(gen)));
        }
    }
    
    std::cout << "\n";
    return records;
}

std::string SmsEngine::summary(const std::vector<SmsRecord>& records) const {
    int success = 0, failed = 0;
    for (const auto& r : records) {
        if (r.success) success++;
        else failed++;
    }
    
    std::ostringstream ss;
    ss << "SMS Batch Summary:\n";
    ss << "  Total: " << records.size() << "\n";
    ss << "  Success: " << success << "\n";
    ss << "  Failed: " << failed << "\n";
    ss << "  Target: " << phone_ << "\n";
    
    return ss.str();
}

bool SmsEngine::save_records(const std::vector<SmsRecord>& records, const std::string& output_path) {
    std::ofstream out(output_path);
    if (!out.is_open()) return false;
    
    out << "[\n";
    for (size_t i = 0; i < records.size(); ++i) {
        const auto& r = records[i];
        out << "  {\n";
        out << "    \"service\": \"" << r.service << "\",\n";
        out << "    \"phone\": \"" << r.phone << "\",\n";
        out << "    \"code\": \"" << r.code << "\",\n";
        out << "    \"message\": \"" << r.message << "\",\n";
        out << "    \"sender\": \"" << r.sender << "\",\n";
        out << "    \"success\": " << (r.success ? "true" : "false") << ",\n";
        out << "    \"http_code\": " << r.http_code << ",\n";
        out << "    \"error\": \"" << r.error << "\",\n";
        out << "    \"duration_ms\": " << r.duration_ms.count() << "\n";
        out << "  }" << (i + 1 < records.size() ? "," : "") << "\n";
    }
    out << "]\n";
    out.close();
    return true;
}

} // namespace otp::core
