#pragma once

#include "../config.hpp"
#include "../coordinate_capture.hpp"
#include "../engine.hpp"
#include "shortcut_queue.hpp"

#include <windows.h>
#include <filesystem>

namespace poe {

using Command = std::function<Json(std::string_view, const Json&, HWND)>;

struct DesktopApp {
    std::filesystem::path directory;
    std::filesystem::path profile;
    Command command;
    std::function<void(const Json&, std::stop_token)> hotkey;
    std::function<Json()> take_events;
    std::function<void(StopScope)> stop;
    std::function<void(std::string_view)> diagnostic;
    CoordinateCapture::Prepare prepare_coordinate_capture;
    CoordinateCapture::Read capture_coordinate;
    std::function<std::uintptr_t()> cached_game_at_cursor;
    std::function<std::optional<TradeItemTarget>()> trade_target;
    std::function<std::string(const TradeItemTarget&, std::stop_token)> copy_trade_item;
    std::function<std::optional<MainWindowSize>()> load_main_window_size;
    std::function<void(const MainWindowSize&)> save_main_window_size;
    bool smoke = false;
};

int run_desktop(HINSTANCE instance, DesktopApp app);
std::optional<std::filesystem::path> pick_folder(HWND owner, const wchar_t* title);
std::optional<std::filesystem::path> pick_task_file(HWND owner, bool save);
std::optional<std::filesystem::path> pick_log_file(HWND owner);

}
