#pragma once
#include <string>
#include <vector>
#include <unordered_map>
#include <optional>

namespace otp::engine {

enum class Phase {
    RESEARCH,
    HTTP_ONLY,
    BROWSER_ONLY,
    FULL
};

class PhaseManager {
public:
    PhaseManager();
    
    // Set phase
    void set_phase(Phase phase);
    
    // Get current phase
    Phase current_phase() const;
    
    // Run phase
    bool run_phase(const std::vector<std::pair<std::string, std::string>>& services,
                   const std::string& phone,
                   const std::string& output_path,
                   const std::string& socket_path = "");
    
    // Get phase description
    std::string phase_description(Phase phase) const;

private:
    Phase current_phase_;
};

} // namespace otp::engine
