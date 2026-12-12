#include "trade_http.hpp"
#include "trade_wait.hpp"
#include "../win_text.hpp"

#include <winhttp.h>

#include <array>
#include <charconv>
#include <cstdint>
#include <memory>

namespace poe {
namespace {

constexpr wchar_t trade_host[] = L"poe.game.qq.com";
constexpr int request_timeout_ms = 3000;

struct InternetClose {
    void operator()(void* value) const { WinHttpCloseHandle(value); }
};
using InternetHandle = std::unique_ptr<void, InternetClose>;

std::optional<std::chrono::seconds> retry_delay(HINTERNET request) {
    using namespace std::chrono;
    std::array<wchar_t, 128> value{};
    DWORD size = static_cast<DWORD>(value.size() * sizeof(wchar_t));
    if (!WinHttpQueryHeaders(request, WINHTTP_QUERY_RETRY_AFTER, WINHTTP_HEADER_NAME_BY_INDEX,
                            value.data(), &size, WINHTTP_NO_HEADER_INDEX)) return std::nullopt;
    const auto field = utf8(value.data());
    int duration = 0;
    const auto parsed = std::from_chars(field.data(), field.data() + field.size(), duration);
    if (parsed.ec == std::errc{} && parsed.ptr == field.data() + field.size() && duration >= 0) return seconds(duration);

    SYSTEMTIME date{};
    FILETIME when{}, now{};
    if (!WinHttpTimeToSystemTime(value.data(), &date) || !SystemTimeToFileTime(&date, &when)) return std::nullopt;
    GetSystemTimeAsFileTime(&now);
    const auto ticks = [](FILETIME time) { return (std::uint64_t(time.dwHighDateTime) << 32) | time.dwLowDateTime; };
    if (ticks(when) <= ticks(now)) return seconds::zero();
    constexpr unsigned ticks_per_second = 10'000'000;
    return seconds((ticks(when) - ticks(now) + ticks_per_second - 1) / ticks_per_second);
}

struct Transfer {
    TradeWait pending;
    std::string payload;
    std::array<char, 8192> buffer{};
};

// WinHTTP 取消后仍可能投递完成通知。最后一个句柄关闭通知负责释放请求体和读取缓冲区。
void CALLBACK completed(HINTERNET, DWORD_PTR context, DWORD status, void*, DWORD length) {
    if (!context) return;
    auto* owner = reinterpret_cast<std::shared_ptr<Transfer>*>(context);
    if (status == WINHTTP_CALLBACK_STATUS_HANDLE_CLOSING) {
        delete owner;
    } else if (status != WINHTTP_CALLBACK_STATUS_HANDLE_CREATED) {
        auto transfer = *owner;
        transfer->pending.complete(status, length);
    }
}

DWORD_PTR observe(HINTERNET request, const std::shared_ptr<Transfer>& transfer) {
    auto lifetime = std::make_unique<std::shared_ptr<Transfer>>(transfer);
    auto context = reinterpret_cast<DWORD_PTR>(lifetime.get());
    constexpr DWORD flags = WINHTTP_CALLBACK_FLAG_HANDLES | WINHTTP_CALLBACK_FLAG_SENDREQUEST_COMPLETE |
        WINHTTP_CALLBACK_FLAG_HEADERS_AVAILABLE | WINHTTP_CALLBACK_FLAG_READ_COMPLETE | WINHTTP_CALLBACK_FLAG_REQUEST_ERROR;
    if (!WinHttpSetOption(request, WINHTTP_OPTION_CONTEXT_VALUE, &context, sizeof(context)) ||
        WinHttpSetStatusCallback(request, completed, flags, 0) == WINHTTP_INVALID_STATUS_CALLBACK) return 0;
    lifetime.release();
    return context;
}

TradeHttpResponse receive(HINTERNET request, Transfer& transfer, std::size_t body_limit) {
    DWORD status = 0;
    DWORD size = sizeof(status);
    if (!WinHttpQueryHeaders(request, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
                            WINHTTP_HEADER_NAME_BY_INDEX, &status, &size, WINHTTP_NO_HEADER_INDEX)) return {};
    TradeHttpResponse response{status, {}, {}};
    if (status == 429) response.retry_after = retry_delay(request);
    if (status != 200) return response;

    auto& buffer = transfer.buffer;
    for (;;) {
        unsigned read = 0;
        if (!WinHttpReadData(request, buffer.data(), static_cast<DWORD>(buffer.size()), nullptr) ||
            !transfer.pending.wait(WINHTTP_CALLBACK_STATUS_READ_COMPLETE, read)) return {};
        if (!read) return response;
        if (response.body.size() + read > body_limit) return {status, {}, {}};
        response.body.append(buffer.data(), read);
    }
}

}

TradeHttpResponse request_trade(std::string_view path, std::string_view body, std::string_view session,
                                std::stop_token stop, std::size_t body_limit) {
    if (stop.stop_requested() || !path.starts_with("/api/trade/")) return {};
    const auto deadline = TradeWait::Clock::now() + std::chrono::milliseconds(request_timeout_ms);
    const InternetHandle client(WinHttpOpen(L"PoeDesktop", WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,
        WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, WINHTTP_FLAG_ASYNC));
    if (!client || !WinHttpSetTimeouts(client.get(), request_timeout_ms, request_timeout_ms,
                                       request_timeout_ms, request_timeout_ms)) return {};
    const InternetHandle connection(WinHttpConnect(client.get(), trade_host, INTERNET_DEFAULT_HTTPS_PORT, 0));
    if (!connection || stop.stop_requested()) return {};
    const wchar_t* accepted[] = {L"application/json", nullptr};
    const InternetHandle request(WinHttpOpenRequest(connection.get(), body.empty() ? L"GET" : L"POST", wide(path).c_str(),
        nullptr, WINHTTP_NO_REFERER, accepted, WINHTTP_FLAG_SECURE));
    DWORD disable = WINHTTP_DISABLE_COOKIES | WINHTTP_DISABLE_REDIRECTS;
    DWORD autologon = WINHTTP_AUTOLOGON_SECURITY_LEVEL_HIGH;
    if (!request || !WinHttpSetOption(request.get(), WINHTTP_OPTION_DISABLE_FEATURE, &disable, sizeof(disable)) ||
        !WinHttpSetOption(request.get(), WINHTTP_OPTION_AUTOLOGON_POLICY, &autologon, sizeof(autologon))) return {};
    DWORD decompression = WINHTTP_DECOMPRESSION_FLAG_GZIP | WINHTTP_DECOMPRESSION_FLAG_DEFLATE;
    WinHttpSetOption(request.get(), WINHTTP_OPTION_DECOMPRESSION, &decompression, sizeof(decompression));

    std::wstring headers;
    if (!body.empty()) headers += L"Content-Type: application/json\r\n";
    if (!session.empty()) headers += L"Cookie: POESESSID=" + wide(session) + L"\r\n";
    auto transfer = std::shared_ptr<Transfer>(new Transfer{{deadline, stop}, std::string(body)});
    const auto context = observe(request.get(), transfer);
    if (!context || stop.stop_requested()) return {};
    unsigned ignored = 0;
    const auto body_size = static_cast<DWORD>(body.size());
    if (!WinHttpSendRequest(request.get(), headers.empty() ? WINHTTP_NO_ADDITIONAL_HEADERS : headers.c_str(),
                            static_cast<DWORD>(headers.size()), body.empty() ? WINHTTP_NO_REQUEST_DATA : transfer->payload.data(),
                            body_size, body_size, context) ||
        !transfer->pending.wait(WINHTTP_CALLBACK_STATUS_SENDREQUEST_COMPLETE, ignored) ||
        !WinHttpReceiveResponse(request.get(), nullptr) ||
        !transfer->pending.wait(WINHTTP_CALLBACK_STATUS_HEADERS_AVAILABLE, ignored)) return {};
    return receive(request.get(), *transfer, body_limit);
}

}
