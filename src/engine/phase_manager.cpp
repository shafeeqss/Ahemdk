#include "engine/phase_manager.hpp"
#include <fstream>
#include <sstream>
#include "engine/dispatcher.hpp"
#include "registry/service_registry.hpp"

namespace otp::engine {

PhaseManager::PhaseManager() : current_phase_(Phase::RESEARCH) {}

void PhaseManager::set_phase(Phase phase) {
    current_phase_ = phase;
}

Phase PhaseManager::current_phase() const {
    return current_phase_;
}

std::string PhaseManager::phase_description(Phase phase) const {
    switch (phase) {
        case Phase::RESEARCH: return "Research phase";
        case Phase::HTTP_ONLY: return "HTTP-only phase (fast)";
        case Phase::BROWSER_ONLY: return "Browser-only phase (stealth)";
        case Phase::FULL: return "Full phase (HTTP + browser)";
        default: return "Unknown phase";
    }
}

bool PhaseManager::run_phase(const std::vector<std::pair<std::string, std::string>>& services,
                             const std::string& phone,
                             const std::string& output_path,
                             const std::string& socket_path) {
    engine::Dispatcher dispatcher(phone);
    
    // Run probes
    auto results = dispatcher.run_all(services, socket_path);
    
    // Save results
    if (!output_path.empty()) {
        return dispatcher.save_records(results, output_path);
    }
    
    return true;
}

} // namespace otp::engine
