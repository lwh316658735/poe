#pragma once

#include "host.hpp"
#include <memory>

namespace poe {

class Hotkeys {
public:
    using Notify = std::function<void(const std::string&, std::string_view)>;
    Hotkeys(Notify notify, std::function<void(std::string_view)> log);
    ~Hotkeys();
    void configure(const Json& settings);

private:
    struct State;
    std::unique_ptr<State> state_;
};

}
