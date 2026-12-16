// tests/test_sms_provider.cpp — regression tests for the GenericSmsProvider
// body builders. The asymmetry they once had (build_json_body gated
// phone=/code= on suppress_auto_fields, build_form_body did not) produced
// duplicate auto fields for form entries that declare their own body_template
// (e.g. flipkart's loginId). Both builders now honour suppression.
//
// Note: expand_tokens does NOT url-encode — it substitutes the raw values,
// so "+{{PHONE}}" becomes "+15551234567" with a literal plus sign.
#include "tests/test_utils.hpp"
#include "core/sms_provider.hpp"
#include <iostream>
#include <string>

void run_sms_provider_tests() {
    using otp::core::GenericSmsProvider;
    using otp::core::ServiceConfig;
    GenericSmsProvider provider;
    int passed = 0;
    int failed = 0;

    // --- form body: per-entry suppression wins (the regression) ----------
    try {
        ServiceConfig svc;
        svc.name = "flipkart";
        svc.headers["Content-Type"] = "application/x-www-form-urlencoded";
        svc.body_template["loginId"] = "+{{PHONE}}";
        svc.suppress_auto_fields = true;
        auto body = provider.build_form_body(svc, "15551234567", "123456", "+15551234567");
        otp::test::assert_eq(body, "loginId=+15551234567", "form_suppress");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }

    // --- form body: no suppression appends auto fields -------------------
    try {
        ServiceConfig svc;
        svc.name = "formsite";
        svc.headers["Content-Type"] = "application/x-www-form-urlencoded";
        auto body = provider.build_form_body(svc, "15551234567", "123456", "+15551234567");
        otp::test::assert_eq(body, "phone=15551234567&code=123456&sender=+15551234567",
                             "form_auto_fields");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }

    // --- form body: template field + auto fields coexist -----------------
    try {
        ServiceConfig svc;
        svc.name = "formsite2";
        svc.headers["Content-Type"] = "application/x-www-form-urlencoded";
        svc.body_template["mobile"] = "{{PHONE}}";
        auto body = provider.build_form_body(svc, "15551234567", "123456", "");
        otp::test::assert_eq(body, "mobile=15551234567&phone=15551234567&code=123456",
                             "form_template_plus_auto");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }

    // --- form body: national_template switches the auto phone field ------
    try {
        ServiceConfig svc;
        svc.name = "formsite3";
        svc.headers["Content-Type"] = "application/x-www-form-urlencoded";
        svc.national_template = "{{NATIONAL}}";
        auto body = provider.build_form_body(svc, "15551234567", "123456", "+15551234567");
        otp::test::assert_eq(body, "phone=5551234567&code=123456&sender=+15551234567",
                             "form_national_template");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }

    // --- JSON body: suppression wins ------------------------------------
    try {
        ServiceConfig svc;
        svc.name = "jsonsite";
        svc.headers["Content-Type"] = "application/json";
        svc.body_template["loginId"] = "+{{PHONE}}";
        svc.suppress_auto_fields = true;
        auto body = provider.build_json_body(svc, "15551234567", "123456", "+15551234567");
        otp::test::assert_eq(body, "{\"loginId\":\"+15551234567\"}", "json_suppress");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }

    // --- JSON body: no suppression appends auto fields -------------------
    // (nlohmann sorts object keys lexicographically: code < phone < sender)
    try {
        ServiceConfig svc;
        svc.name = "jsonsite2";
        svc.headers["Content-Type"] = "application/json";
        auto body = provider.build_json_body(svc, "15551234567", "123456", "+15551234567");
        otp::test::assert_eq(body,
                             "{\"code\":\"123456\",\"phone\":\"15551234567\",\"sender\":\"+15551234567\"}",
                             "json_auto_fields");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }

    // --- JSON body: empty sender omits the sender field ------------------
    try {
        ServiceConfig svc;
        svc.name = "jsonsite3";
        svc.headers["Content-Type"] = "application/json";
        auto body = provider.build_json_body(svc, "15551234567", "123456", "");
        otp::test::assert_eq(body, "{\"code\":\"123456\",\"phone\":\"15551234567\"}",
                             "json_empty_sender");
        passed++;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << "\n";
        failed++;
    }

    std::cout << "SMS provider tests passed: " << passed << "\n";
    std::cout << "SMS provider tests failed: " << failed << "\n";
}