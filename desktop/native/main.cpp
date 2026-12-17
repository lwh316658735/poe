#include "runtime_events.hpp"
#include "host/panel_access.hpp"
#include "config.hpp"
#include "engine.hpp"
#include "flow_graph.hpp"
#include "host/host.hpp"
#include "ocr_monitor.hpp"
#include "task_execution.hpp"
#include "win_text.hpp"

#include <shellapi.h>
#include <deque>
#include <fstream>
#include <mutex>
#include <set>
#include <thread>

namespace poe {
namespace {

namespace fs = std::filesystem;
struct Options { fs::path directory, profile, configs, log; bool smoke = false; };

Options entry_options() {
    std::wstring executable(32768, L'\0');
    const auto size = GetModuleFileNameW(nullptr, executable.data(), static_cast<DWORD>(executable.size()));
    if (!size || size == executable.size()) throw std::runtime_error("无法获取应用路径");
    executable.resize(size);
    Options options;
    options.directory = fs::path(executable).parent_path();
    int argc = 0;
    auto* argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv) throw std::runtime_error("命令行格式无效");
    struct Free { LPWSTR* args; ~Free() { LocalFree(args); } } free{argv};
    for (int index = 1; index < argc; ++index) {
        const std::wstring_view arg(argv[index]);
        if (arg == L"--smoke") options.smoke = true;
        else if (arg == L"--config-dir" && index + 1 < argc) options.configs = fs::absolute(fs::path(argv[++index]));
        else if (arg == L"--diagnostic-log" && index + 1 < argc) options.log = fs::absolute(fs::path(argv[++index]));
        else throw std::runtime_error("未知启动参数");
    }
    if (options.smoke && (options.configs.empty() || options.log.empty())) {
        throw std::runtime_error("冒烟检查需要隔离配置路径和日志路径");
    }
    if (options.configs.empty()) options.configs = options.directory / "configs";
    options.profile = options.smoke ? options.configs.parent_path() / "webview-profile" : options.directory / ".webview2";
    return options;
}

class Runtime {
public:
    explicit Runtime(const Options& options);
    Json invoke(std::string_view method, const Json& params, HWND owner);
    Json take_events(bool closing = false);
    void finish() {
        ocr_.stop();
        engine_.shutdown();
        monitor_.request_stop();
        monitor_.join();
        take_events(true);
    }
    void hotkey(const Json& params, std::stop_token interrupt);
    void log(std::string_view message);
    void stop(StopScope scope) {
        if (scope == StopScope::all || ocr_.calibrating()) ocr_.stop();
        engine_.stop_all();
    }
    WindowInfo prepare_coordinate_capture(std::string_view expected) const {
        if (ocr_.active()) throw std::runtime_error("请先停止自动药剂或校准");
        return engine_.prepare_coordinate_capture(expected);
    }
    Json capture_coordinate(const WindowInfo& target, ScreenPoint point, std::string_view name);
    std::uintptr_t cached_game_at_cursor() const { return engine_.cached_game_at_cursor(); }
    std::optional<TradeItemTarget> trade_target() const { return engine_.trade_target(); }
    std::string copy_trade_item(const TradeItemTarget& target, std::stop_token stop) { return engine_.copy_trade_item(target, stop); }
    std::optional<MainWindowSize> load_main_window_size() const { return configuration_.load_main_window_size(); }
    void save_main_window_size(const MainWindowSize& size) const { configuration_.save_main_window_size(size); }

private:
    void emit(std::string event, Json data);
    Json snapshot();
    std::string panel_selection() const;
    Json config_request(std::string_view method, const Json& params);
    void toggle(std::stop_token interrupt, std::string kind, std::string id = {}, bool delayed = false);
    bool running(std::string_view kind, std::string_view id = {}) const;
    void save_document(std::string_view name, Json doc);
    void protect_tasks(const Json& proposed) const;
    void changed(std::string_view name);
    void coordinate_saved(const std::string& resolution, const std::string& name);
    void monitor(std::stop_token stop);
    ConfigStore configuration_;
    fs::path diagnostic_;
    std::mutex mutex_;
    RuntimeEvents events_;
    RuntimeEvents::Coordinates unsaved_coordinates_;
    Json window_ = {{"available", false}, {"foreground", false}, {"width", 0}, {"height", 0}};
    std::string selected_task_;
    Engine engine_;
    ocr::Monitor ocr_;
    std::jthread monitor_;
};

Runtime::Runtime(const Options& options)
    : configuration_(options.configs), diagnostic_(options.log),
      engine_([this](std::string event, Json data) { emit(std::move(event), std::move(data)); }),
      ocr_([this] { return engine_.game_window(); },
          [this](const Json& changes) { configuration_.update_settings(changes); changed("settings"); },
          [this](const Json& state) { emit("ocr.state", state); },
          [this](std::string_view key, const WindowInfo& target, std::stop_token stop, flask::Clock::time_point expires) {
              return engine_.press_flask(key, target, stop, expires);
          }),
      monitor_([this](std::stop_token stop) { monitor(stop); }) {}

void Runtime::monitor(std::stop_token stop) {
    try {
        for (;;) {
            wait_for(stop, 0.15);
            auto next = engine_.window_status();
            std::lock_guard lock(mutex_);
            if (window_ == next) continue;
            window_ = std::move(next);
            emit("window.status", window_);
        }
    } catch (const Cancelled&) {
        return;
    } catch (const std::exception& error) {
        log(error.what());
    }
}

void Runtime::emit(std::string event, Json data) {
    events_.push(std::move(event), std::move(data));
}

void Runtime::log(std::string_view message) {
    OutputDebugStringW((wide(message) + L"\n").c_str());
    if (!diagnostic_.empty()) {
        std::lock_guard lock(mutex_);
        std::ofstream stream(diagnostic_, std::ios::binary | std::ios::app);
        stream << message << '\n';
    }
    emit("log.batch", {{"messages", Json::array({message})}});
}

Json Runtime::take_events(bool closing) {
    if (!closing) ocr_.poll(configuration_.documents().at("settings"));
    auto batch = events_.take();
    auto result = Json::array();
    // 暂时写入失败时保留最新值，下一次坐标更新或退出时重试，避免按定时器持续写盘。
    if (!batch.coordinates.empty() || (closing && !unsaved_coordinates_.empty())) {
        batch.coordinates.merge(unsaved_coordinates_);
        unsaved_coordinates_.clear();
        try {
            auto doc = configuration_.documents().at("coordinates");
            for (const auto& [key, position] : batch.coordinates)
                doc[key.first][key.second] = position;
            save_document("coordinates", std::move(doc));
        } catch (const std::exception& error) {
            if (closing) throw;
            unsaved_coordinates_ = std::move(batch.coordinates);
            batch.messages.push_back(std::string("坐标保存失败，将在下次更新或退出时重试：") + error.what());
        }
    }
    for (auto& [name, event] : batch.latest) {
        if (name == "task.state") event["data"] = engine_.state();
        result.push_back(std::move(event));
    }
    if (batch.dropped) batch.messages.push_front("日志繁忙，已省略 " + std::to_string(batch.dropped) + " 条");
    if (!batch.messages.empty()) result.push_back({{"event", "log.batch"},
        {"data", {{"messages", std::move(batch.messages)}, {"dropped", batch.dropped}}}});
    return result;
}

Json Runtime::snapshot() {
    auto result = configuration_.documents();
    result["versions"] = configuration_.versions();
    result["runtime"] = engine_.state();
    result["ocr"] = ocr_.state();
    result["selectedTask"] = selected_task_;
    std::lock_guard lock(mutex_);
    result["window"] = window_;
    return result;
}

void Runtime::protect_tasks(const Json& proposed) const {
    const auto& previous = configuration_.documents().at("reforge").at("tasks");
    const auto& next = member(proposed, "tasks");
    auto state = engine_.state();
    std::vector<std::string> pending;
    for (const auto& job : state.at("running")) {
        if (text(job, "kind") == "reforge") pending.push_back(text(job, "id"));
    }
    std::set<std::string> visited;
    while (!pending.empty()) {
        auto id = std::move(pending.back());
        pending.pop_back();
        if (!visited.insert(id).second) continue;
        const auto& before = member(previous, id);
        if (!before.is_object()) continue;
        if (before != member(next, id)) throw std::runtime_error("正在运行的任务或其引用链不可编辑");
        for (const auto& child : task_references(before, true)) pending.push_back(child);
    }
    for (const auto& [key, task] : next.items()) {
        if (task != member(previous, key)) reject_removed_task_nodes(task);
        for (const auto& id : task_references(task, false)) {
            if (flag(member(previous, id), "is_subtask") && !flag(member(next, id), "is_subtask")) {
                throw std::runtime_error("该子任务仍被引用，请先调整引用步骤");
            }
        }
    }
}

void Runtime::save_document(std::string_view name, Json doc) {
    if (name == "reforge") protect_tasks(doc);
    configuration_.save(name, std::move(doc));
    if (name == "reforge" && !configuration_.documents().at("reforge").at("tasks").contains(selected_task_)) {
        selected_task_.clear();
        emit("task.selection", selected_task_);
    }
    changed(name);
}

void Runtime::changed(std::string_view name) {
    emit("config.changed", {{"document", name}, {"version", configuration_.versions().at(name)}});
}

bool Runtime::running(std::string_view kind, std::string_view id) const {
    const auto state = engine_.state();
    for (const auto& task : state.at("running")) {
        if (text(task, "kind") == kind && (id.empty() || text(task, "id") == id)) return true;
    }
    return false;
}

void Runtime::toggle(std::stop_token interrupt, std::string kind, std::string id, bool delayed) {
    if (running(kind, id)) engine_.stop(kind, id);
    else engine_.start(std::move(kind), std::move(id), configuration_.documents(), delayed, interrupt);
}

void Runtime::coordinate_saved(const std::string& resolution, const std::string& name) {
    const auto key = std::pair{resolution, name};
    events_.discard_coordinate(key);
    unsaved_coordinates_.erase(key);
}

Json Runtime::capture_coordinate(const WindowInfo& target, ScreenPoint point, std::string_view name) {
    auto result = engine_.capture_coordinate(target, point);
    if (!name.empty()) {
        auto coordinates = configuration_.documents().at("coordinates");
        coordinates[result.at("resolution").get<std::string>()][name] = Json::array({result["x"], result["y"]});
        save_document("coordinates", std::move(coordinates));
        coordinate_saved(result.at("resolution").get<std::string>(), std::string(name));
    }
    return result;
}

void Runtime::hotkey(const Json& params, std::stop_token interrupt) {
    if (interrupt.stop_requested()) return;
    const auto action = text(params, "action");
    const auto phase = text(params, "phase");
    if (action == "left" || action == "right") {
        if (phase == "down") engine_.start(action, {}, configuration_.documents(), false, interrupt);
        else toggle(interrupt, action);
    } else if (action == ocr::toggle_action) {
        ocr_.toggle(configuration_.documents().at("settings"), interrupt);
    } else if (action == "timing") {
        if (running("timing")) engine_.stop("timing");
        else engine_.start_timing(configuration_.documents(), interrupt);
    } else if (action == "reforge") {
        if (!selected_task_.empty()) toggle(interrupt, "reforge", selected_task_, true);
    } else if (action == "previous" || action == "next") {
        std::vector<std::string> ids;
        for (const auto& [id, task] : configuration_.documents().at("reforge").at("tasks").items())
            if (!flag(task, "is_subtask")) ids.push_back(id);
        if (ids.empty()) return;
        auto current = std::find(ids.begin(), ids.end(), selected_task_);
        if (current == ids.end()) current = ids.begin();
        else if (action == "next" && std::next(current) != ids.end()) ++current;
        else if (action == "previous" && current != ids.begin()) --current;
        selected_task_ = *current;
        emit("task.selection", selected_task_);
    }
}

Json Runtime::config_request(std::string_view method, const Json& params) {
    const auto document = text(params, "document");
    if (!configuration_.versions().contains(document)) throw std::runtime_error("未知配置");
    if (method == "config.mutate") {
        auto doc = configuration_.changed_document(params);
        if (document == "timing" && running("timing", text(params, "op") == "clear" ? "" : text(params, "id")))
            throw std::runtime_error("请先停止定时任务再修改");
        save_document(document, std::move(doc));
        if (document == "coordinates") coordinate_saved(text(params, "resolution"), text(params, "id"));
    }
    const auto& doc = configuration_.documents().at(document);
    Json result = {{"document", document}, {"version", configuration_.versions().at(document)}};
    if (method == "config.get" || document == "inventory") result["value"] = doc;
    else if (document == "coordinates") result["entries"] = doc.at(text(params, "resolution"));
    else {
        result["task_counter"] = doc.at("task_counter");
        result["task"] = member(doc.at("tasks"), text(params, "id"));
    }
    return result;
}

std::string Runtime::panel_selection() const {
    const auto& task = member(configuration_.documents().at("reforge").at("tasks"), selected_task_);
    return task.is_object() && !flag(task, "is_subtask") ? selected_task_ : "";
}

Json Runtime::invoke(std::string_view method, const Json& params, HWND owner) {
    if (method == "panel.selection") return panel_selection();
    if (method == "app.get") return snapshot();
    if (method == "panel.get") {
        auto tasks = panel::tasks(configuration_.documents().at("reforge").at("tasks"));
        auto runtime = panel::runtime(engine_.state());
        std::lock_guard lock(mutex_);
        return {{"tasks", std::move(tasks)}, {"runtime", std::move(runtime)},
            {"selectedTask", panel_selection()}, {"window", panel::window(window_)}, {"ocr", panel::ocr_state(ocr_.state())}};
    }
    if (method == "panel.validate" || method == "task.select") {
        const auto& task = member(configuration_.documents().at("reforge").at("tasks"), text(params, "id"));
        if (!task.is_object() || (method == "panel.validate" && flag(task, "is_subtask")))
            throw std::runtime_error("任务不存在或已删除");
        if (method == "panel.validate") return Json::object();
    }
    if (method == "app.ready") return Json::object();
    if (method.starts_with("ocr.")) return ocr_.command(method, params, configuration_.documents().at("settings"));
    if (method == "config.updateSettings") {
        const auto& changes = member(params, "changes");
        if (changes.contains(ocr::setting)) throw std::runtime_error("请在自动药剂页修改校准");
        if (ocr_.active() && (flask::changes_settings(changes) || changes.contains(ocr::hotkey_setting))) {
            throw std::runtime_error("请先停止自动药剂或校准，再修改设置");
        }
        const auto& settings = configuration_.update_settings(changes);
        changed("settings");
        return settings;
    }
    if (method == "config.get" || method == "config.mutate") return config_request(method, params);
    if (method == "task.import") {
        if (auto path = pick_task_file(owner, false)) {
            const auto id = configuration_.import_task(*path);
            changed("reforge");
            return {{"id", id}};
        }
    } else if (method == "task.export") {
        if (auto path = pick_task_file(owner, true)) configuration_.export_task(text(params, "id"), *path);
    } else if (method == "log.export") {
        const auto contents = text(params, "text");
        if (contents.empty()) throw std::runtime_error("暂无可导出的日志");
        if (auto path = pick_log_file(owner)) write_text_file(*path, contents);
    } else if (method == "task.select") {
        selected_task_ = text(params, "id");
        emit("task.selection", selected_task_);
    } else if (method == "task.stop") engine_.stop(text(params, "kind"), text(params, "id"));
    else if (method == "task.stopAll") stop(StopScope::all);
    else throw std::runtime_error("未授权的应用命令");
    return Json::object();
}

}
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE, PWSTR, int) {
    using namespace poe;
    Options options;
    try {
        options = entry_options();
        SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
        const auto instance_key = L"Local\\PoeDesktop-" + std::to_wstring(std::hash<std::wstring>{}(options.configs.wstring()));
        const auto lock = CreateMutexW(nullptr, FALSE, instance_key.c_str());
        if (!lock) throw std::runtime_error("无法创建应用实例锁");
        struct Close { HANDLE lock; ~Close() { CloseHandle(lock); } } close{lock};
        if (GetLastError() == ERROR_ALREADY_EXISTS) throw std::runtime_error("这个配置目录已有一个新版应用在运行");
        Runtime runtime(options);
        const int status = run_desktop(instance, {
            options.directory, options.profile,
            [&](auto method, const auto& params, HWND window) { return runtime.invoke(method, params, window); },
            [&](const auto& event, auto interrupt) { runtime.hotkey(event, interrupt); },
            [&] { return runtime.take_events(); }, [&](StopScope scope) { runtime.stop(scope); },
            [&](auto message) { runtime.log(message); },
            [&](auto expected) { return runtime.prepare_coordinate_capture(expected); },
            [&](const auto& target, auto point, auto name) { return runtime.capture_coordinate(target, point, name); },
            [&] { return runtime.cached_game_at_cursor(); },
            [&] { return runtime.trade_target(); },
            [&](const auto& target, auto stop) { return runtime.copy_trade_item(target, stop); },
            [&] { return runtime.load_main_window_size(); },
            [&](const auto& size) { runtime.save_main_window_size(size); },
            options.smoke,
        });
        runtime.finish();
        return status;
    } catch (const std::exception& error) {
        if (!options.log.empty()) std::ofstream(options.log, std::ios::binary | std::ios::app) << error.what() << '\n';
        if (!options.smoke) MessageBoxW(nullptr, wide(error.what()).c_str(), L"流放之路工具", MB_ICONERROR);
        return 1;
    }
}
