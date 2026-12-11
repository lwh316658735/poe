#include "trade_auth.hpp"
#include "trade_http.hpp"
#include "../win_text.hpp"

#include <wincred.h>

namespace poe {
namespace {

constexpr wchar_t credential_target[] = L"PoeDesktop/Trade/poe.game.qq.com";
constexpr std::size_t response_limit = 64 * 1024;

std::optional<TradeCredential> read_credential(std::string_view profile) {
    PCREDENTIALW raw = nullptr;
    if (!CredReadW(credential_target, CRED_TYPE_GENERIC, 0, &raw)) {
        if (GetLastError() == ERROR_NOT_FOUND) return std::nullopt;
        throw std::runtime_error("无法读取 Windows 凭据");
    }
    const std::unique_ptr<CREDENTIALW, decltype(&CredFree)> credential(raw, &CredFree);
    if (!credential->CredentialBlob || credential->CredentialBlobSize > CRED_MAX_CREDENTIAL_BLOB_SIZE) {
        throw std::runtime_error("Windows 凭据格式无效");
    }
    std::string value(reinterpret_cast<const char*>(credential->CredentialBlob), credential->CredentialBlobSize);
    const auto separator = value.find('\n');
    // Existing manual and legacy entries contain only the session value.
    if (separator == value.npos) return TradeCredential{std::move(value), false};
    const bool same_profile = std::string_view(value).substr(separator + 1) == profile;
    value.resize(separator);
    return TradeCredential{std::move(value), same_profile};
}

void save_credential(const TradeCredential& session, std::string_view profile) {
    auto value = session.value;
    if (session.has_browser_profile) value.append(1, '\n').append(profile);
    if (value.size() > CRED_MAX_CREDENTIAL_BLOB_SIZE) throw std::runtime_error("Windows 凭据超过大小限制");
    CREDENTIALW credential{};
    credential.Type = CRED_TYPE_GENERIC;
    credential.TargetName = const_cast<wchar_t*>(credential_target);
    credential.CredentialBlobSize = static_cast<DWORD>(value.size());
    credential.CredentialBlob = reinterpret_cast<BYTE*>(value.data());
    credential.Persist = CRED_PERSIST_LOCAL_MACHINE;
    if (!CredWriteW(&credential, 0)) throw std::runtime_error("无法保存 Windows 凭据");
}

void delete_credential() {
    if (!CredDeleteW(credential_target, CRED_TYPE_GENERIC, 0) && GetLastError() != ERROR_NOT_FOUND) {
        throw std::runtime_error("无法删除 Windows 凭据");
    }
}

TradeCheck verify_session(std::string_view value, std::stop_token stop) {
    const auto response = request_trade("/api/trade/ignore", {}, value, stop, response_limit);
    if (!response.status) return TradeCheck::network_error;
    return classify_trade_response(response.status, response.body);
}

}

TradeAuthAccess windows_trade_auth(const std::filesystem::path& app_profile) {
    const auto profile = utf8(app_profile.lexically_normal().native());
    return {[profile] { return read_credential(profile); },
            [profile](const TradeCredential& value) { save_credential(value, profile); }, delete_credential, verify_session};
}

}
