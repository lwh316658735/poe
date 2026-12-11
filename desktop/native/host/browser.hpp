#pragma once

#include "host.hpp"
#include <memory>
#include <span>

namespace poe {

class Browser {
public:
    enum class Page { main, task_panel, trade_prices, trade_preview };
    struct WritableBuffer {
        std::span<const std::uint8_t> data;
        std::shared_ptr<void> lifetime;
    };
    Browser();
    ~Browser();
    Browser(const Browser&) = delete;
    Browser& operator=(const Browser&) = delete;

    void open(HWND owner, const std::filesystem::path& directory, const std::filesystem::path& profile,
              Page page, std::function<void(Json)> request, std::function<void(std::string)> failed);
    void resize(HWND owner);
    void visible(bool value);
    bool ready() const;
    void send(const Json& message);
    void send_read_only_buffer(std::span<const std::uint8_t> data, const Json& metadata);
    WritableBuffer send_writable_buffer(std::size_t size, const Json& metadata);

private:
    struct State;
    std::shared_ptr<State> state_;
};

}
