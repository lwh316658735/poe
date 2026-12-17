#pragma once

#include "resolution.hpp"
#include "workflow.hpp"

#include <cstdint>
#include <functional>
#include <memory>
#include <optional>
#include <stdexcept>
#include <utility>

namespace poe {

class ClipboardBusy : public std::runtime_error {
public:
    ClipboardBusy() : std::runtime_error("无法打开剪贴板") {}
};

struct WindowInfo {
    std::uintptr_t handle = 0;
    bool foreground = false;
    int x = 0;
    int y = 0;
    int width = 0;
    int height = 0;
    bool operator==(const WindowInfo&) const = default;
    bool available() const { return handle != 0 && supported_resolution(width, height); }
    bool contains(int screen_x, int screen_y) const;
    std::string resolution() const;
};

class Platform {
public:
    virtual ~Platform() = default;
    virtual WindowInfo game() const = 0;
    virtual std::uintptr_t cached_game_at_cursor() const { return 0; }
    virtual std::pair<int, int> cursor() const = 0;
    virtual bool failsafe() const = 0;
    virtual bool modifiers_pressed() const { return false; }
    virtual void move(int x, int y) = 0;
    virtual void click(std::string_view button) = 0;
    virtual void press(std::string_view key, bool game_only) = 0;
    virtual bool press_if(std::string_view key, const std::function<bool()>& ready) = 0;
    virtual void hold(std::string_view key) = 0;
    virtual void release(std::string_view key) = 0;
    virtual void clear_clipboard() = 0;
    virtual std::uint32_t clipboard_sequence() const = 0;
    virtual std::string read_clipboard(std::optional<std::uint32_t> after_sequence = std::nullopt) = 0;
};

std::unique_ptr<Platform> windows_platform();
unsigned virtual_key(std::string_view key);
std::string virtual_key_name(unsigned key);

}
