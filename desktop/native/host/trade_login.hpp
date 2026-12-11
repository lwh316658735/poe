#pragma once

#include <windows.h>
#include <filesystem>
#include <functional>
#include <memory>

namespace poe {

class TradeLoginWindow {
public:
    enum class Mode { sign_in, switch_account, restore, clear };
    using Cookie = std::function<void(std::string_view)>;
    using Closed = std::function<void(std::string_view)>;

    void open(HWND owner, const std::filesystem::path& directory, std::filesystem::path profile,
              Mode mode, std::string_view saved_session, Cookie cookie, Closed closed);
    void poll();
    void close();

private:
    struct State;
    std::shared_ptr<State> state_;
};

}
