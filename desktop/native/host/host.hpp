#pragma once

#include "../workflow.hpp"

#include <windows.h>
#include <filesystem>

namespace poe {

using Command = std::function<Json(std::string_view, const Json&, HWND)>;

struct DesktopApp {
    std::filesystem::path directory;
    std::filesystem::path profile;
    Command command;
    std::function<Json()> take_events;
    std::function<void()> stop;
    std::function<void(std::string_view)> diagnostic;
    bool smoke = false;
};

int run_desktop(HINSTANCE instance, DesktopApp app);
std::optional<std::filesystem::path> pick_folder(HWND owner);
std::optional<std::filesystem::path> pick_task_file(HWND owner, bool save);
std::optional<std::filesystem::path> pick_log_file(HWND owner);

}
