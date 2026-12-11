#pragma once

#include <windows.h>
#include <filesystem>
#include <functional>
#include <memory>

namespace poe {

class TradeLoginWindow {
public:
    using Cookie = std::function<void(std::string_view)>;
    using Closed = std::function<void(std::string_view)>;

    void open(HWND owner, const std::filesystem::path& directory, std::filesystem::path profile,
              Cookie cookie, Closed closed);
    void close();

private:
    struct State;
    std::shared_ptr<State> state_;
};

}
