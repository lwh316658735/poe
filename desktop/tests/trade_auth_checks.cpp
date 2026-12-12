#include "host/trade_auth.hpp"

#include <chrono>
#include <iostream>

namespace {

using namespace poe;
using namespace std::chrono_literals;

void expect(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

struct Fixture {
    std::optional<std::string> stored;
    bool stored_from_browser = false;
    bool fail_read = false;
    bool fail_save = false;
    bool fail_erase = false;
    TradeAuth auth{TradeAuthAccess{
        [this]() -> std::optional<TradeCredential> {
            if (fail_read) throw std::runtime_error("read failure");
            if (!stored) return std::nullopt;
            return TradeCredential{*stored, stored_from_browser};
        },
        [this](const TradeCredential& credential) {
            if (fail_save) throw std::runtime_error("save failure");
            stored = credential.value;
            stored_from_browser = credential.has_browser_profile;
        },
        [this] {
            if (fail_erase) throw std::runtime_error("erase failure");
            stored.reset();
            stored_from_browser = false;
        },
        [](std::string_view value, std::stop_token stop) {
            if (value == "late_result") {
                while (!stop.stop_requested()) std::this_thread::sleep_for(1ms);
            }
            if (value == "expired_session") return TradeCheck::expired;
            if (value == "unavailable_session") return TradeCheck::network_error;
            if (value == "limited_session") return TradeCheck::rate_limited;
            return TradeCheck::valid;
        }
    }};
};

TradeAuth::Update finish(TradeAuth& auth) {
    const auto deadline = std::chrono::steady_clock::now() + 2s;
    while (std::chrono::steady_clock::now() < deadline) {
        const auto updated = auth.poll();
        if (updated != TradeAuth::Update::none) return updated;
        std::this_thread::sleep_for(1ms);
    }
    throw std::runtime_error("trade verification did not finish");
}

void shared_login_checks() {
    std::optional<TradeCredential> store = TradeCredential{"simulated", true};
    auto access = TradeAuthAccess{
        [&] { return store; },
        [&](const TradeCredential& credential) { store = credential; },
        [&] { store.reset(); },
        [](std::string_view, std::stop_token) { return TradeCheck::valid; }
    };
    TradeAuth first(access);
    first.get();
    finish(first);
    auto second_access = access;
    second_access.read = [&]() -> std::optional<TradeCredential> {
        if (!store) return std::nullopt;
        return TradeCredential{store->value, false};
    };
    TradeAuth second(second_access);
    second.get();
    finish(second);
    expect(second.current_session().has_value(), "second directory could not use shared login");
    expect(second.clear(), "shared erase failed");
    second.finish_clear({});
    expect(!store && !second.current_session() && first.current_session(), "shared erase scope changed");
    TradeAuth reopened(access);
    expect(reopened.get().at("status") == "signedOut", "reopened directory retained erased login");
}

void response_classification() {
    expect(classify_trade_response(200, R"({"result":[]})") == TradeCheck::valid, "empty ignore list should verify");
    expect(classify_trade_response(200, R"({"result":{}})") == TradeCheck::unexpected_response, "invalid schema accepted");
    expect(classify_trade_response(200, "<html>sign in</html>") == TradeCheck::unexpected_response, "login page accepted");
    expect(classify_trade_response(302, "") == TradeCheck::unexpected_response, "unexpected redirect accepted");
    expect(classify_trade_response(401, R"({"error":{"code":8}})") == TradeCheck::expired, "anonymous cookie accepted");
    expect(classify_trade_response(429, "") == TradeCheck::rate_limited, "rate limiting not reported");
}

void manual_and_replacement() {
    Fixture fixture;
    expect(fixture.auth.get().at("status") == "signedOut", "fresh state is signed in");
    expect(fixture.auth.snapshot().at("startupRecoveryFailed") == false, "no saved session raised a startup warning");
    for (const auto invalid : {"", "POESESSID=", "token; Other=other", "token\r\nHeader:value"}) {
        try { fixture.auth.submit(invalid); }
        catch (const std::runtime_error&) { continue; }
        throw std::runtime_error("invalid input accepted");
    }
    fixture.auth.submit(" POESESSID=manual_session\t");
    expect(fixture.auth.snapshot().at("pending") == "verifying", "manual verification not shown");
    finish(fixture.auth);
    expect(fixture.stored == "manual_session", "manual session not saved");
    expect(!fixture.stored_from_browser, "manual session must not use a browser profile");
    expect(fixture.auth.snapshot().at("status") == "valid", "manual session not validated");
    expect(fixture.auth.snapshot().dump().find(*fixture.stored) == std::string::npos, "session leaked in state");

    for (const auto rejected : {"expired_session", "unavailable_session", "limited_session"}) {
        fixture.auth.submit(rejected);
        finish(fixture.auth);
        expect(fixture.stored == "manual_session", "unverified replacement was saved");
        expect(fixture.auth.snapshot().at("status") == "valid", "prior session lost after failed replacement");
        expect(!fixture.auth.snapshot().at("message").get<std::string>().empty(), "verification failure not reported");
    }
    fixture.auth.begin_login();
    expect(fixture.auth.login_cookie("official_session"), "official cookie not accepted for verification");
    expect(finish(fixture.auth) == TradeAuth::Update::login_finished, "login window not released");
    expect(fixture.stored == "official_session", "verified official session did not replace the old session");
    expect(fixture.stored_from_browser, "browser provenance was not saved");
}

void saved_and_storage_errors() {
    Fixture restored;
    restored.stored = "official_session";
    expect(restored.auth.get().at("pending") == "verifying", "saved session not checked on opening");
    finish(restored.auth);
    expect(restored.auth.snapshot().at("status") == "valid", "saved session not restored");
    expect(restored.auth.snapshot().at("startupRecoveryFailed") == false, "successful startup raised a warning");
    restored.fail_save = true;
    restored.auth.submit("other_session");
    finish(restored.auth);
    expect(restored.stored == "official_session", "failed write replaced saved session");
    expect(!restored.auth.snapshot().at("message").get<std::string>().empty(), "write error not shown");
    restored.fail_erase = true;
    restored.auth.clear();
    expect(restored.auth.snapshot().at("clearResult").at("profile") == "skipped", "failed erase hid profile outcome");
    expect(restored.stored && restored.auth.snapshot().at("status") == "valid", "failed erase discarded active session");
    expect(!restored.auth.snapshot().at("message").get<std::string>().empty(), "erase error not shown");

    Fixture expired;
    expired.stored = "expired_session";
    expired.fail_read = true;
    expect(expired.auth.get().at("canVerify") == true, "read error cannot be retried");
    expect(expired.auth.snapshot().at("startupRecoveryFailed") == true, "startup read error was not reported");
    expired.fail_read = false;
    expired.auth.verify();
    finish(expired.auth);
    expect(expired.auth.snapshot().at("status") == "expired", "saved expired session not reported");
    expired.auth.clear();
    expect(!expired.stored && expired.auth.snapshot().at("status") == "signedOut", "clear did not remove saved session");
}

void discarded_results() {
    Fixture fixture;
    fixture.stored = "original_session";
    fixture.auth.get();
    finish(fixture.auth);
    fixture.auth.begin_login();
    expect(fixture.auth.login_cookie("late_result"), "official cookie not checked");
    fixture.auth.cancel_login();
    finish(fixture.auth);
    expect(fixture.stored == "original_session", "cancelled result replaced old session");
    expect(!fixture.auth.login_cookie("after_close"), "cookie accepted after closing login");

    fixture.auth.submit("late_result");
    fixture.auth.clear();
    finish(fixture.auth);
    fixture.auth.finish_clear({});
    expect(!fixture.stored, "late result recreated cleared credential");
    expect(fixture.auth.snapshot().at("status") == "signedOut", "late result restored the signed-in state");
}

void browser_recovery() {
    Fixture fixture;
    fixture.stored = "expired_session";
    fixture.stored_from_browser = true;
    fixture.auth.get();
    expect(finish(fixture.auth) == TradeAuth::Update::restore_browser, "expired browser session did not trigger recovery");
    expect(fixture.auth.snapshot().at("pending") == "restoring", "recovery status missing");
    expect(fixture.auth.snapshot().at("startupRecoveryFailed") == false, "warning raised before browser recovery finished");
    expect(fixture.auth.browser_session() == "expired_session", "browser lacked its saved session");
    expect(fixture.auth.login_cookie("new_session"), "profile cookie did not verify");
    expect(finish(fixture.auth) == TradeAuth::Update::login_finished, "verification did not complete recovery");
    expect(fixture.stored == "new_session" && fixture.stored_from_browser, "refreshed session did not replace the old one");
    expect(fixture.auth.snapshot().at("status") == "valid", "recovered session not validated");
    expect(fixture.auth.snapshot().at("startupRecoveryFailed") == false, "successful recovery raised a warning");
    expect(fixture.auth.begin_login(), "switching accounts must start with a fresh profile");
    fixture.auth.cancel_login();
    fixture.auth.submit("manual_session");
    finish(fixture.auth);
    expect(!fixture.stored_from_browser, "manual replacement retained browser provenance");
}

void abandon_browser_recovery() {
    Fixture fixture;
    fixture.stored = "expired_session";
    fixture.stored_from_browser = true;
    fixture.auth.get();
    finish(fixture.auth);
    expect(fixture.auth.cancel_login(), "redirect to login did not complete recovery");
    expect(fixture.auth.snapshot().at("status") == "expired", "expired session not reported after recovery failed");
    expect(fixture.auth.snapshot().at("startupRecoveryFailed") == true, "failed browser recovery did not raise a warning");
    expect(!fixture.auth.snapshot().at("message").get<std::string>().empty(), "recovery failure has no sign-in hint");
    fixture.auth.verify();
    finish(fixture.auth);
    expect(fixture.auth.clear(), "clear during recovery failed");
    expect(fixture.auth.snapshot().at("pending") == "clearing" && fixture.auth.snapshot().at("canClear") == false,
        "clear completed before browser-profile cleanup");
    expect(!fixture.auth.login_cookie("late_cookie"), "late browser callback recreated login after clear");
    fixture.auth.finish_clear("profile could not be cleared");
    const auto result = fixture.auth.snapshot().at("clearResult");
    expect(result.at("credential") == "cleared" && result.at("profile") == "failed", "partial clear lost");
    expect(fixture.auth.snapshot().at("canClear") == true && fixture.auth.clear(), "profile cleanup cannot be retried");
    fixture.auth.finish_clear({});
    expect(fixture.auth.snapshot().at("clearResult").at("profile") == "cleared", "successful retry lost");
    expect(!fixture.stored && fixture.auth.snapshot().at("status") == "signedOut", "clear retained the old session");
    expect(fixture.auth.snapshot().at("startupRecoveryFailed") == false, "clear retained the startup warning");
}

void lookup_browser_recovery() {
    Fixture fixture;
    fixture.stored = "official_session";
    fixture.stored_from_browser = true;
    fixture.auth.get();
    finish(fixture.auth);
    const auto original = fixture.auth.current_session().value();
    expect(fixture.auth.reject_session(original.revision, true) == TradeAuth::Update::restore_browser,
        "rejected lookup did not start browser recovery");
    expect(!fixture.auth.current_session() && fixture.auth.browser_session() == original.value,
        "browser recovery did not retain its rejected session for restoration");
    expect(fixture.auth.snapshot().at("startupRecoveryFailed") == false, "lookup recovery raised a startup warning");
    expect(fixture.auth.login_cookie("renewed_session"), "recovered browser session was not checked");
    expect(finish(fixture.auth) == TradeAuth::Update::login_finished, "recovery did not finalize the login window");
    const auto renewed = fixture.auth.current_session().value();
    expect(renewed.value == "renewed_session", "lookup cannot use the renewed session");
    expect(fixture.auth.reject_session(original.revision, true) == TradeAuth::Update::none,
        "a stale lookup rejection invalidated the recovered session");
    expect(fixture.auth.reject_session(renewed.revision, false) == TradeAuth::Update::state &&
        fixture.auth.snapshot().at("pending") == "idle", "an automatic retry started a second recovery");
    expect(!fixture.auth.begin_login() && fixture.auth.browser_session() == renewed.value,
        "interactive sign-in did not remember which profile session to replace");
    fixture.auth.cancel_login();

    fixture.auth.submit("manual_session");
    finish(fixture.auth);
    const auto manual = fixture.auth.current_session().value();
    expect(fixture.auth.reject_session(manual.revision, true) == TradeAuth::Update::state,
        "manually entered login attempted browser recovery");
}

void startup_warning_lifecycle() {
    Fixture fixture;
    fixture.stored = "unavailable_session";
    expect(fixture.auth.get().at("startupRecoveryFailed") == false, "startup warned before verification finished");
    finish(fixture.auth);
    expect(fixture.auth.snapshot().at("startupRecoveryFailed") == true, "startup network failure did not warn");
    expect(fixture.auth.get().at("pending") == "idle", "opening the trade page restarted the startup attempt");
    fixture.auth.submit("manual_session");
    finish(fixture.auth);
    expect(fixture.auth.snapshot().at("startupRecoveryFailed") == false, "successful sign-in retained an old startup warning");

    Fixture signed_out;
    signed_out.auth.get();
    signed_out.auth.submit("expired_session");
    finish(signed_out.auth);
    expect(signed_out.auth.snapshot().at("startupRecoveryFailed") == false, "manual error raised a startup warning");
}

}

int main() {
    try {
        shared_login_checks();
        response_classification();
        manual_and_replacement();
        saved_and_storage_errors();
        discarded_results();
        browser_recovery();
        abandon_browser_recovery();
        lookup_browser_recovery();
        startup_warning_lifecycle();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
