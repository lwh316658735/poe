#include "trade_auth.hpp"
#include "../win_text.hpp"

#include <wincred.h>
#include <winhttp.h>

#include <array>
#include <chrono>

namespace poe {
namespace {

constexpr wchar_t credential_target[] = L"PoeDesktop/Trade/poe.game.qq.com";
constexpr wchar_t trade_host[] = L"poe.game.qq.com";
constexpr wchar_t verification_path[] = L"/api/trade/ignore";
constexpr std::size_t response_limit = 64 * 1024;
constexpr int request_timeout_ms = 3000;

struct InternetClose {
    void operator()(void* value) const { WinHttpCloseHandle(value); }
};
using InternetHandle = std::unique_ptr<void, InternetClose>;

std::optional<std::string> read_credential() {
    PCREDENTIALW raw = nullptr;
    if (!CredReadW(credential_target, CRED_TYPE_GENERIC, 0, &raw)) {
        if (GetLastError() == ERROR_NOT_FOUND) return std::nullopt;
        throw std::runtime_error("无法读取 Windows 凭据");
    }
    const std::unique_ptr<CREDENTIALW, decltype(&CredFree)> credential(raw, &CredFree);
    if (!credential->CredentialBlob || credential->CredentialBlobSize > trade_session_limit) {
        throw std::runtime_error("Windows 凭据格式无效");
    }
    return std::string(reinterpret_cast<const char*>(credential->CredentialBlob), credential->CredentialBlobSize);
}

void save_credential(std::string_view value) {
    CREDENTIALW credential{};
    credential.Type = CRED_TYPE_GENERIC;
    credential.TargetName = const_cast<wchar_t*>(credential_target);
    credential.CredentialBlobSize = static_cast<DWORD>(value.size());
    credential.CredentialBlob = reinterpret_cast<BYTE*>(const_cast<char*>(value.data()));
    credential.Persist = CRED_PERSIST_LOCAL_MACHINE;
    if (!CredWriteW(&credential, 0)) throw std::runtime_error("无法保存 Windows 凭据");
}

void delete_credential() {
    if (!CredDeleteW(credential_target, CRED_TYPE_GENERIC, 0) && GetLastError() != ERROR_NOT_FOUND) {
        throw std::runtime_error("无法删除 Windows 凭据");
    }
}

TradeCheck receive_check(HINTERNET request, std::stop_token stop) {
    DWORD status = 0;
    DWORD size = sizeof(status);
    if (!WinHttpQueryHeaders(request, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
                            WINHTTP_HEADER_NAME_BY_INDEX, &status, &size, WINHTTP_NO_HEADER_INDEX)) {
        return TradeCheck::network_error;
    }
    if (status != 200) return classify_trade_response(status, {});

    std::array<char, 4096> buffer{};
    std::string body;
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(request_timeout_ms);
    while (!stop.stop_requested() && std::chrono::steady_clock::now() < deadline) {
        DWORD read = 0;
        if (!WinHttpReadData(request, buffer.data(), static_cast<DWORD>(buffer.size()), &read)) break;
        if (!read) return classify_trade_response(status, body);
        if (body.size() + read > response_limit) return TradeCheck::unexpected_response;
        body.append(buffer.data(), read);
    }
    return TradeCheck::network_error;
}

TradeCheck verify_session(std::string_view value, std::stop_token stop) {
    const InternetHandle client(WinHttpOpen(L"PoeDesktop", WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,
        WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0));
    if (!client || !WinHttpSetTimeouts(client.get(), request_timeout_ms, request_timeout_ms,
                                       request_timeout_ms, request_timeout_ms)) return TradeCheck::network_error;
    const InternetHandle connection(WinHttpConnect(client.get(), trade_host, INTERNET_DEFAULT_HTTPS_PORT, 0));
    if (!connection || stop.stop_requested()) return TradeCheck::network_error;
    const wchar_t* accepted[] = {L"application/json", nullptr};
    const InternetHandle request(WinHttpOpenRequest(connection.get(), L"GET", verification_path, nullptr,
        WINHTTP_NO_REFERER, accepted, WINHTTP_FLAG_SECURE));
    DWORD disable = WINHTTP_DISABLE_COOKIES | WINHTTP_DISABLE_REDIRECTS;
    DWORD autologon = WINHTTP_AUTOLOGON_SECURITY_LEVEL_HIGH;
    if (!request || !WinHttpSetOption(request.get(), WINHTTP_OPTION_DISABLE_FEATURE, &disable, sizeof(disable)) ||
        !WinHttpSetOption(request.get(), WINHTTP_OPTION_AUTOLOGON_POLICY, &autologon, sizeof(autologon))) {
        return TradeCheck::network_error;
    }
    const auto header = L"Cookie: POESESSID=" + wide(value);
    if (!WinHttpSendRequest(request.get(), header.c_str(), static_cast<DWORD>(header.size()),
                            WINHTTP_NO_REQUEST_DATA, 0, 0, 0) || stop.stop_requested() ||
        !WinHttpReceiveResponse(request.get(), nullptr) || stop.stop_requested()) return TradeCheck::network_error;
    return receive_check(request.get(), stop);
}

}

TradeAuthAccess windows_trade_auth() {
    return {read_credential, save_credential, delete_credential, verify_session};
}

}
