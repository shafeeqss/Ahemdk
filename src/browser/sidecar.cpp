#include "browser/sidecar.hpp"
#include <nlohmann/json.hpp>
#include <fstream>
#include <sstream>
#include <iostream>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <fcntl.h>
#include <cstring>
#include <arpa/inet.h>
#include <chrono>
#include <thread>
#include <cstdio>

namespace otp::browser {

// Forward decl: defined below start_sidecar (file-local, used within it).
static std::string harness_path(const std::string& socket_path);

bool start_sidecar(const std::string& socket_path, const BrowserConfig& config) {
    // Ensure the socket's parent directory exists.
    std::string dir = socket_path;
    auto slash = dir.find_last_of('/');
    if (slash != std::string::npos && slash > 0) {
        dir = socket_path.substr(0, slash);
        std::string mk = "mkdir -p \"" + dir + "\"";
        if (std::system(mk.c_str()) != 0) {
            std::cerr << "mkdir failed for " << dir << "\n";
            return false;
        }
    }
    // Reuse a stale socket path.
    unlink(socket_path.c_str());

    // Persist browser config for the harness to read at start.
    std::ofstream cfg("/tmp/otp-flooder/browser_config.json");
    cfg << "{\n";
    cfg << "  \"user_agent\": \"" << config.user_agent << "\",\n";
    cfg << "  \"viewport\": [" << config.viewport_width << ", " << config.viewport_height << "],\n";
    cfg << "  \"stealth\": " << (config.stealth ? "true" : "false") << "\n";
    cfg << "}\n";
    cfg.close();

    // Fork the Playwright harness. The child binds the socket at socket_path.
    pid_t child = fork();
    if (child < 0) {
        std::cerr << "fork failed\n";
        return false;
    }
    if (child == 0) {
        // Redirect (not close) stdout/stderr to /dev/null: CPython maps closed
        // fds 1/2 to sys.stdout/sys.stderr = None, and the harness's first
        // sys.stderr.write would then raise AttributeError and kill it.
        int devnull = open("/dev/null", O_WRONLY);
        if (devnull >= 0) {
            dup2(devnull, 1);
            dup2(devnull, 2);
            if (devnull > 2) close(devnull);
        }
        std::string script = "python3 " + harness_path(socket_path)
                             + " --socket \""
                             + socket_path + "\" --config /tmp/otp-flooder/browser_config.json";
        if (!config.proxy_url.empty()) {
            script += " --proxy \"" + config.proxy_url + "\"";
        }
        int ret = std::system(script.c_str());
        exit(ret);
    }

    // Parent: wait for the harness to bind the socket, then confirm connect.
    // Chromium launch + context creation can take 20-30s on slow systems.
    auto deadline = std::chrono::system_clock::now() + std::chrono::seconds(60);
    int probe_fd = socket(AF_UNIX, SOCK_STREAM, 0);
    bool bound = false;
    while (std::chrono::system_clock::now() < deadline) {
        struct sockaddr_un addr;
        addr.sun_family = AF_UNIX;
        strncpy(addr.sun_path, socket_path.c_str(), sizeof(addr.sun_path) - 1);
        if (connect(probe_fd, reinterpret_cast<struct sockaddr*>(&addr), sizeof(addr)) == 0) {
            bound = true;
            break;
        }
        close(probe_fd);
        probe_fd = socket(AF_UNIX, SOCK_STREAM, 0);
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
    }
    close(probe_fd);
    return bound;
}

bool stop_sidecar(const std::string& socket_path) {
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return false;
    
    struct sockaddr_un addr;
    addr.sun_family = AF_UNIX;
    strncpy(addr.sun_path, socket_path.c_str(), sizeof(addr.sun_path) - 1);
    
    if (connect(fd, reinterpret_cast<struct sockaddr*>(&addr), sizeof(addr)) < 0) {
        close(fd);
        return false;
    }
    
    const char* msg = "{\"jsonrpc\":\"2.0\",\"method\":\"stop\",\"params\":[],\"id\":null}";
    write(fd, msg, strlen(msg));
    
    // Wait for the harness to confirm and close.
    char buf[256];
    ssize_t n = read(fd, buf, sizeof(buf));
    close(fd);
    
    return n > 0;
}

std::string rpc_send(const std::string& socket_path, const std::string& request_json) {
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return std::string{};
    
    struct sockaddr_un addr;
    addr.sun_family = AF_UNIX;
    strncpy(addr.sun_path, socket_path.c_str(), sizeof(addr.sun_path) - 1);
    
    if (connect(fd, reinterpret_cast<struct sockaddr*>(&addr), sizeof(addr)) < 0) {
        close(fd);
        return std::string{};
    }
    
    // Send the request as one newline-delimited JSON-RPC line. The harness
    // splits request lines on "\n"; without a trailing delimiter the whole
    // line is stranded and the reply comes back blank.
    write(fd, request_json.c_str(), request_json.length());
    write(fd, "\n", 1);
    
    // Read the reply. reply() uses sendall, so the whole reply arrives in one
    // chunk with a trailing "\n"; stop after the first chunk so we do not block
    // waiting for a harness EOF that never comes (the CLI closes after reading).
    char buf[65536];
    std::string reply;
    ssize_t n;
    while ((n = read(fd, buf, sizeof(buf))) > 0) {
        reply.append(buf, n);
        break;
    }
    close(fd);
    return reply;
}

// Directory that contains playwright_sidecar.py: the CMake copy_sidecar target
// places it in build/ alongside the binary, so this resolves to the binary's
// directory via /proc/self/exe. Used by harness_path() to locate the harness.
const char* playwright_dir() {
    static std::string dir;
    static bool init = false;
    if (!init) {
        char buf[4096];
        ssize_t n = readlink("/proc/self/exe", buf, sizeof(buf) - 1);
        if (n > 0) { buf[n] = '\0'; std::string p = buf;
            dir = p.substr(0, p.find_last_of('/')); }
        else { dir = "."; }
        init = true;
    }
    return dir.c_str();
}

// Resolve the Playwright harness script: the CMake copy-at-configure step
// places playwright_sidecar.py in build/ (where the CLI is normally run from),
// and the source copy lives in src/browser/. Returns an absolute path so the
// fork works regardless of the process's working directory.
static std::string harness_path(const std::string& socket_path) {
    std::string candidates[3] = {
        std::string(playwright_dir()) + "/playwright_sidecar.py",
        std::string(playwright_dir()) + "/build/playwright_sidecar.py",
        std::string(playwright_dir()) + "/src/browser/playwright_sidecar.py",
    };
    for (const auto& c : candidates) {
        FILE* f = std::fopen(c.c_str(), "r");
        if (f) { std::fclose(f); return c; }
        std::fclose(f);
    }
    // Fall back to the CLI's own directory (where the binary was exec'd from).
    char buf[4096];
    ssize_t n = readlink("/proc/self/exe", buf, sizeof(buf) - 1);
    if (n > 0) { buf[n] = '\0'; std::string d = buf; d = d.substr(0, d.find_last_of('/'));
        std::string here = d + "/playwright_sidecar.py";
        FILE* f = std::fopen(here.c_str(), "r");
        if (f) { std::fclose(f); return here; }
        std::fclose(f);
    }
    return candidates[0];
}

std::optional<BrowserProbeResult> probe_service(const std::string& socket_path,
                                                const std::string& service_name,
                                                const std::string& url) {
    auto start = std::chrono::system_clock::now();
    auto result = BrowserProbeResult{};
    result.service = service_name;
    result.url = url;
    result.timestamp = start;
    result.duration_ms = std::chrono::milliseconds(0);

    // Minimal probe: navigate to the URL and confirm the harness responds.
    // The harness must already be started (start_sidecar) before this is called.
    nlohmann::json params = {{"url", url}};
    nlohmann::json req = {
        {"jsonrpc", "2.0"},
        {"method", "goto"},
        {"params", params},
        {"id", 1},
    };
    std::string reply = rpc_send(socket_path, req.dump());
    result.duration_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now() - start);

    if (reply.empty()) {
        result.success = false;
        result.error = "sidecar no reply";
        return result;
    }
    try {
        auto r = nlohmann::json::parse(reply);
        result.success = r.contains("result");
        result.response = r.dump();
    } catch (...) {
        result.success = false;
        result.response = reply;
    }
    return result;
}

} // namespace otp::browser
