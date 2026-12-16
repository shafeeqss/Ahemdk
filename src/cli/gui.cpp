#include "cli/gui.hpp"
#include <iomanip>
#include <sstream>

namespace otp::cli {

void Gui::start_panel(std::ostream& out) {
    const char* box = "\u250C\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2510"  // ┌───────┐
                      "\u2502";                                          // │
    (void)box;
    const char* h = "\u2500"; // ─
    const char* v = "\u2502"; // │
    const char* corner_tl = "\u250C"; // ┌
    const char* corner_tr = "\u2510"; // ┐
    const char* corner_bl = "\u2514"; // └
    const char* corner_br = "\u2518"; // ┘
    const char* mid_h = "\u2500"; // ─
    const char* mid_v = "\u2502"; // │

    out << corner_tl;
    for (int i = 0; i < 28; ++i) out << h;
    out << corner_tr << "\n";

    out << v << " OTP Flooder — Live Send Control " << v << "\n";

    out << v;
    for (int i = 0; i < 28; ++i) out << h;
    out << corner_tr << "\n";

    out << v << " Phone: " << std::left << std::setw(18)
        << (phone_.empty() ? std::string("(none)") : phone_) << v << "\n";
    out << v << " Delay: " << std::left << std::setw(18)
        << (delay_ > 0 ? std::to_string(delay_) + "s" : std::string("(none)"));
    out << v << "\n";
    out << v << " Sites: " << std::left << std::setw(18)
        << (sites_.size() ? std::to_string(sites_.size()) : std::string("(none)"));
    out << v << "\n";
    out << v << " Preset: " << std::left << std::setw(18)
        << (preset_.empty() ? std::string("(none)") : preset_);
    out << v << "\n";

    out << corner_bl;
    for (int i = 0; i < 28; ++i) out << h;
    out << corner_br << "\n\n";
}

void Gui::set_phone(const std::string& phone) {
    phone_ = phone;
}

void Gui::set_delay(int seconds) {
    delay_ = seconds;
}

void Gui::select_sites(const std::vector<std::string>& sites) {
    sites_ = sites;
}

void Gui::render_status(std::ostream& out,
                        const std::vector<core::SmsRecord>& records) {
    int success = 0, failed = 0;
    for (const auto& r : records) {
        if (r.success) ++success; else ++failed;
    }

    out << "┌" << std::string(30, '─') << "┐\n";
    out << "│ Live Status Grid                  │\n";
    out << "├" << std::string(30, '─') << "┤\n";
    out << "│ Phone: " << std::left << std::setw(24)
        << (phone_.empty() ? std::string("(none)") : phone_) << "│\n";
    out << "│ Delay: " << std::left << std::setw(24)
        << (delay_ > 0 ? std::to_string(delay_) + "s" : std::string("(none)"))
        << "│\n";
    out << "│ Sites: " << std::left << std::setw(24)
        << (sites_.size() ? std::to_string(sites_.size())
                          : std::string("(none)")) << "│\n";
    out << "├" << std::string(30, '─') << "┤\n";
    out << "│ Sent: " << std::left << std::setw(24)
        << std::to_string(records.size()) << "│\n";
    out << "│ Success: " << std::left << std::setw(24)
        << std::to_string(success) << "│\n";
    out << "│ Failed: " << std::left << std::setw(24)
        << std::to_string(failed) << "│\n";
    out << "├" << std::string(30, '─') << "┤\n";
    out << "│ Preset:  " << std::left << std::setw(19)
         << (preset_.empty() ? std::string("(none)") : preset_) << "│\n";
    out << "│ Template: \"verify ur account\"   │\n";
    out << "└" << std::string(30, '─') << "┘\n";
}

} // namespace otp::cli
