#pragma once
#include <string>

namespace otp::browser {

// Sends one JSON-RPC request over the Unix socket and returns the raw reply
// bytes. The CLI logs both directions; the harness (browser engine) does not.
std::string rpc_send(const std::string& socket_path, const std::string& request_json);

} // namespace otp::browser
