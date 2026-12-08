#pragma once

#include "platform.hpp"

#include <functional>
#include <memory>

namespace poe {

class Engine {
public:
    using Emit = std::function<void(std::string, Json)>;

    explicit Engine(Emit emit, std::unique_ptr<Platform> platform = windows_platform());
    ~Engine();
    Engine(const Engine&) = delete;
    Engine& operator=(const Engine&) = delete;

    void start(std::string kind, std::string id, const Json& documents, bool delayed = false);
    void stop(std::string_view kind, std::string_view id = {});
    void stop_all();
    Json state() const;
    Json window_status() const;
    Json capture_coordinate() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}
