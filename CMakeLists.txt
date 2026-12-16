cmake_minimum_required(VERSION 3.20)
project(otp-flooder LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_BUILD_TYPE Release)

# Dependencies
find_package(CURL REQUIRED)
find_package(SQLite3 REQUIRED)
find_package(nlohmann_json REQUIRED)

# Source files
set(SOURCES
    src/core/nanp_validation.cpp
    src/core/synthetic_persona.cpp
    src/core/rate_limiter.cpp
    src/core/response_parser.cpp
    src/core/sms_template.cpp
    src/core/sms_provider.cpp
    src/core/sms_engine.cpp
    src/http/engine.cpp
    src/browser/sidecar.cpp
    src/browser/stealth.cpp
    src/engine/dispatcher.cpp
    src/engine/preset.cpp
    src/engine/phase_manager.cpp
    src/proxy/manager.cpp
    src/detect/fingerprint.cpp
    src/registry/service_registry.cpp
    src/cli/main.cpp
    src/cli/gui.cpp
    src/cli/config.cpp
    src/cli/output.cpp
)

# Executable
add_executable(otp-flooder ${SOURCES})

target_include_directories(otp-flooder PRIVATE
    ${CURL_INCLUDE_DIRS}
    ${SQLite3_INCLUDE_DIRS}
    ${nlohmann_json_INCLUDE_DIRS}
    src
)

target_link_libraries(otp-flooder PRIVATE
    ${CURL_LIBRARIES}
    sqlite3
    ${nlohmann_json_LIBRARIES}
)

# Test suite
set(TEST_SOURCES
    tests/test_main.cpp
    tests/test_nanp_validation.cpp
    tests/test_rate_limiter.cpp
    tests/test_response_parser.cpp
    tests/test_sms_provider.cpp
    src/core/nanp_validation.cpp
    src/core/synthetic_persona.cpp
    src/core/rate_limiter.cpp
    src/core/response_parser.cpp
    src/core/sms_provider.cpp
)
add_executable(test-suite ${TEST_SOURCES})
target_include_directories(test-suite PRIVATE src)
target_link_libraries(test-suite PRIVATE ${CURL_LIBRARIES} sqlite3 ${nlohmann_json_LIBRARIES})

# STEP-0 browser harness: copy the Playwright sidecar into build/ at configure
# time so the CLI (run from build/) can fork build/playwright_sidecar.py.
set(SIDECAR_SRC ${CMAKE_CURRENT_SOURCE_DIR}/src/browser/playwright_sidecar.py)
set(SIDECAR_DST ${CMAKE_CURRENT_BINARY_DIR}/playwright_sidecar.py)
add_custom_command(
    OUTPUT ${SIDECAR_DST}
    COMMAND ${CMAKE_COMMAND} -E copy ${SIDECAR_SRC} ${SIDECAR_DST}
    DEPENDS ${SIDECAR_SRC}
    COMMENT "Copying playwright sidecar into build/"
)
add_custom_target(copy_sidecar ALL DEPENDS ${SIDECAR_DST}
    COMMAND ${CMAKE_COMMAND} -E copy ${SIDECAR_SRC} ${SIDECAR_DST})

# STEP-0 proof: the CLI runs from build/ and loads config/flow-jw.json and
# sitepack/default.json as RELATIVE paths (see main.cpp:registry.load and
# dispatcher.cpp:std::ifstream flow). Those files live at the project root, but
# build/config and build/sitepack were never created, so run-from-build produced
# "flow file missing" / "0 services". Mirror them into build/ alongside the
# harness so the exact `cd build && ./otp-flooder --flow config/flow-jw.json`
# command resolves its relative paths correctly.
set(FLW_SRC ${CMAKE_CURRENT_SOURCE_DIR}/config/flow-jw.json)
set(FLW_DST ${CMAKE_CURRENT_BINARY_DIR}/config/flow-jw.json)
add_custom_command(
    OUTPUT ${FLW_DST}
    COMMAND ${CMAKE_COMMAND} -E copy ${FLW_SRC} ${FLW_DST}
    DEPENDS ${FLW_SRC}
    COMMENT "Copying config/flow-jw.json into build/config/"
)
set(SP_SRC ${CMAKE_CURRENT_SOURCE_DIR}/sitepack/default.json)
set(SP_DST ${CMAKE_CURRENT_BINARY_DIR}/sitepack/default.json)
add_custom_command(
    OUTPUT ${SP_DST}
    COMMAND ${CMAKE_COMMAND} -E copy ${SP_SRC} ${SP_DST}
    DEPENDS ${SP_SRC}
    COMMENT "Copying sitepack/default.json into build/sitepack/"
)
add_custom_target(copy_flow ALL DEPENDS ${FLW_DST}
    COMMAND ${CMAKE_COMMAND} -E copy ${FLW_SRC} ${FLW_DST})
add_custom_target(copy_sitepack ALL DEPENDS ${SP_DST}
    COMMAND ${CMAKE_COMMAND} -E copy ${SP_SRC} ${SP_DST})
