#include "browser/rpc.hpp"
#include "browser/sidecar.hpp"

namespace otp::browser {

// RPC transport: wraps the socket send in sidecar.cpp. The sidecar owns process
// lifecycle; rpc.cpp owns the single-request transport the dispatcher drives.
std::string rpc_send(const std::string& socket_path, const std::string& request_json) {
    return otp::browser::rpc_send(socket_path, request_json);
}

} // namespace otp::browser
