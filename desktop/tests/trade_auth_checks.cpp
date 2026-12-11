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
    bool fail_read = false;
    bool fail_save = false;
    bool fail_erase = false;
    TradeAuth auth{TradeAuthAccess{
        [this] {
            if (fail_read) throw std::runtime_error("read failure");
            return stored;
        },
        [this](std::string_view value) {
            if (fail_save) throw std::runtime_error("save failure");
            stored = value;
        },
        [this] {
            if (fail_erase) throw std::runtime_error("erase failure");
            stored.reset();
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
    for (const auto invalid : {"", "POESESSID=", "token; Other=other", "token\r\nHeader:value"}) {
        try { fixture.auth.submit(invalid); }
        catch (const std::runtime_error&) { continue; }
        throw std::runtime_error("invalid input accepted");
    }
    fixture.auth.submit(" POESESSID=manual_session\t");
    expect(fixture.auth.snapshot().at("pending") == "verifying", "manual verification not shown");
    finish(fixture.auth);
    expect(fixture.stored == "manual_session", "manual session not saved");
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
}

void saved_and_storage_errors() {
    Fixture restored;
    restored.stored = "official_session";
    expect(restored.auth.get().at("pending") == "verifying", "saved session not checked on opening");
    finish(restored.auth);
    expect(restored.auth.snapshot().at("status") == "valid", "saved session not restored");
    restored.fail_save = true;
    restored.auth.submit("other_session");
    finish(restored.auth);
    expect(restored.stored == "official_session", "failed write replaced saved session");
    expect(!restored.auth.snapshot().at("message").get<std::string>().empty(), "write error not shown");
    restored.fail_erase = true;
    restored.auth.clear();
    expect(restored.stored && restored.auth.snapshot().at("status") == "valid", "failed erase discarded active session");
    expect(!restored.auth.snapshot().at("message").get<std::string>().empty(), "erase error not shown");

    Fixture expired;
    expired.stored = "expired_session";
    expired.fail_read = true;
    expect(expired.auth.get().at("canVerify") == true, "read error cannot be retried");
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
    expect(!fixture.stored, "late result recreated cleared credential");
    expect(fixture.auth.snapshot().at("status") == "signedOut", "late result restored the signed-in state");
}

}

int main() {
    try {
        response_classification();
        manual_and_replacement();
        saved_and_storage_errors();
        discarded_results();
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
