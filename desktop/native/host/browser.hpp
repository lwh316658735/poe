#pragma once

#include "host.hpp"
#include <memory>

namespace poe {

class Browser {
public:
    Browser();
    ~Browser();
    Browser(const Browser&) = delete;
    Browser& operator=(const Browser&) = delete;

    void open(HWND owner, const std::filesystem::path& directory, const std::filesystem::path& profile,
              bool panel, std::function<void(Json)> request, std::function<void(std::string)> failed);
    void resize(HWND owner);
    void visible(bool value);
    bool ready() const;
    void send(const Json& message);

private:
    struct State;
    std::shared_ptr<State> state_;
};

}
