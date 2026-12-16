#pragma once
#include <string>
#include <vector>
#include <iostream>
#include "core/sms_engine.hpp"

namespace otp::cli {

// Graphical control panel: selects phone, delay, and site targets.
// Headless CLI -> drawn as a box-drawing window with a live status grid.
class Gui {
public:
    Gui() = default;

    // Draw the graphical control panel.
    void start_panel(std::ostream& out);

    // Selectable settings.
    void set_phone(const std::string& phone);
    void set_delay(int seconds);
    void select_sites(const std::vector<std::string>& sites);
    void select_preset(const std::string& name);

    // Live status grid of sent messages.
    void render_status(std::ostream& out,
                       const std::vector<core::SmsRecord>& records);

private:
    std::string phone_ = "";
    int delay_ = 3;
    std::vector<std::string> sites_;
    std::string preset_ = "";
};

} // namespace otp::cli
