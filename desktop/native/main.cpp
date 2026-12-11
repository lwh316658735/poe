#include "config.hpp"
#include "engine.hpp"
#include "flow_graph.hpp"
#include "host/host.hpp"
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
    Json take_events();
    void log(std::string_view message);
    void stop() { engine_.stop_all(); }
    WindowInfo prepare_coordinate_capture(std::string_view expected) const { return engine_.prepare_coordinate_capture(expected); }
    Json capture_coordinate(const WindowInfo& target, ScreenPoint point, std::string_view name);
    std::optional<TradeItemTarget> trade_target() const { return engine_.trade_target(); }
    std::string copy_trade_item(const TradeItemTarget& target, std::stop_token stop) { return engine_.copy_trade_item(target, stop); }
    std::optional<MainWindowSize> load_main_window_size() const { return configuration_.load_main_window_size(); }
    void save_main_window_size(const MainWindowSize& size) const { configuration_.save_main_window_size(size); }

private:
    void emit(std::string event, Json data);
    Json snapshot();
    void hotkey(const Json& params);
    void toggle(std::string kind, std::string id = {}, bool delayed = false);
    bool running(std::string_view kind, std::string_view id = {}) const;
    void save_document(std::string_view name, const Json& doc);
    void protect_tasks(const Json& proposed) const;
    void apply_coordinate(const Json& params);
    void monitor(std::stop_token stop);
    ConfigStore configuration_;
    fs::path diagnostic_;
    std::mutex mutex_;
    std::deque<Json> events_;
    Json window_ = {{"available", false}, {"foreground", false}, {"width", 0}, {"height", 0}};
    std::string selected_task_;
    Engine engine_;
    std::jthread monitor_;
};

Runtime::Runtime(const Options& options)
    : configuration_(options.configs), diagnostic_(options.log),
      engine_([this](std::string event, Json data) { emit(std::move(event), std::move(data)); }),
      monitor_([this](std::stop_token stop) { monitor(stop); }) {}

void Runtime::monitor(std::stop_token stop) {
    try {
        for (;;) {
            wait_for(stop, 0.15);
            auto next = engine_.window_status();
            std::lock_guard lock(mutex_);
            if (window_ == next) continue;
            window_ = std::move(next);
            if (events_.size() >= 512) events_.pop_front();
            events_.push_back({{"event", "window.status"}, {"data", window_}});
        }
    } catch (const Cancelled&) {
        return;
    } catch (const std::exception& error) {
        log(error.what());
    }
}

void Runtime::emit(std::string event, Json data) {
    std::lock_guard lock(mutex_);
    if (events_.size() >= 512) events_.pop_front();
    events_.push_back({{"event", std::move(event)}, {"data", std::move(data)}});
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

Json Runtime::take_events() {
    std::deque<Json> pending;
    {
        std::lock_guard lock(mutex_);
        pending.swap(events_);
    }
    auto result = Json::array();
    auto logs = Json::array();
    bool state_changed = false;
    for (auto& event : pending) {
        const auto name = text(event, "event");
        if (name == "task.state") state_changed = true;
        else if (name == "coordinate.updated") {
            try { apply_coordinate(event.at("data")); }
            catch (const std::exception& error) { logs.push_back(error.what()); }
        } else if (name == "log.batch") {
            for (const auto& message : event["data"]["messages"]) logs.push_back(message);
        } else result.push_back(std::move(event));
    }
    if (state_changed) result.push_back({{"event", "task.state"}, {"data", engine_.state()}});
    if (!logs.empty()) result.push_back({{"event", "log.batch"}, {"data", {{"messages", std::move(logs)}}}});
    return result;
}

Json Runtime::snapshot() {
    auto result = configuration_.documents();
    result["runtime"] = engine_.state();
    result["canImportLegacy"] = !configuration_.has_local_data();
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

void Runtime::save_document(std::string_view name, const Json& doc) {
    if (name == "reforge") protect_tasks(doc);
    configuration_.save(name, doc);
    emit("app.changed", Json::object());
}

bool Runtime::running(std::string_view kind, std::string_view id) const {
    const auto state = engine_.state();
    for (const auto& task : state.at("running")) {
        if (text(task, "kind") == kind && (id.empty() || text(task, "id") == id)) return true;
    }
    return false;
}

void Runtime::toggle(std::string kind, std::string id, bool delayed) {
    if (running(kind, id)) engine_.stop(kind, id);
    else engine_.start(std::move(kind), std::move(id), configuration_.documents(), delayed);
}

void Runtime::apply_coordinate(const Json& params) {
    const auto resolution = text(params, "resolution");
    const auto name = text(params, "name");
    const auto& position = member(params, "position");
    if (resolution.empty() || name.empty() || !position.is_array() || position.size() != 2) {
        throw std::runtime_error("坐标参数无效");
    }
    auto configs = configuration_.documents().at("coordinates");
    configs[resolution][name] = position;
    save_document("coordinates", configs);
}

Json Runtime::capture_coordinate(const WindowInfo& target, ScreenPoint point, std::string_view name) {
    auto result = engine_.capture_coordinate(target, point);
    if (!name.empty()) {
        apply_coordinate({{"name", name}, {"resolution", result["resolution"]},
            {"position", Json::array({result["x"], result["y"]})}});
    }
    return result;
}

void Runtime::hotkey(const Json& params) {
    const auto action = text(params, "action");
    const auto phase = text(params, "phase");
    if (action == "stop") { engine_.stop_all(); return; }
    if (action == "left" || action == "right") {
        if (phase == "up") engine_.stop(action);
        else if (phase == "down") engine_.start(action, {}, configuration_.documents());
        else toggle(action);
    } else if (action == "timing") {
        if (running("timing")) engine_.stop("timing");
        else for (const auto& [id, task] : configuration_.documents().at("timing").at("tasks").items()) {
            if (flag(task, "active", true)) engine_.start("timing", id, configuration_.documents());
        }
    } else if (action == "reforge") {
        if (!selected_task_.empty()) toggle("reforge", selected_task_, true);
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

Json Runtime::invoke(std::string_view method, const Json& params, HWND owner) {
    if (method == "app.get") return snapshot();
    if (method == "app.ready") return Json::object();
    if (method == "config.updateSettings") {
        const auto& settings = configuration_.update_settings(member(params, "changes"));
        emit("app.changed", Json::object());
        return settings;
    }
    if (method == "config.save") {
        const auto document = text(params, "document");
        if (document == "settings") throw std::runtime_error("应用设置须按字段更新");
        save_document(document, member(params, "value"));
    } else if (method == "config.importLegacy") {
        if (!engine_.state().at("running").empty()) throw std::runtime_error("导入配置前请停止所有任务");
        if (auto path = pick_folder(owner)) {
            configuration_.import_legacy(*path);
            emit("app.changed", Json::object());
        }
    } else if (method == "task.import") {
        if (auto path = pick_task_file(owner, false)) {
            const auto id = configuration_.import_task(*path);
            emit("app.changed", Json::object());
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
    } else if (method == "task.start") {
        engine_.start(text(params, "kind"), text(params, "id"), configuration_.documents(), flag(params, "delayed"));
    } else if (method == "task.stop") engine_.stop(text(params, "kind"), text(params, "id"));
    else if (method == "task.startTiming") {
        for (const auto& [id, task] : configuration_.documents().at("timing").at("tasks").items()) {
            if (flag(task, "active", true)) engine_.start("timing", id, configuration_.documents());
        }
    }
    else if (method == "task.stopAll") engine_.stop_all();
    else if (method == "hotkey.trigger") hotkey(params);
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
        return run_desktop(instance, {
            options.directory, options.profile,
            [&](auto method, const auto& params, HWND window) { return runtime.invoke(method, params, window); },
            [&] { return runtime.take_events(); }, [&] { runtime.stop(); },
            [&](auto message) { runtime.log(message); },
            [&](auto expected) { return runtime.prepare_coordinate_capture(expected); },
            [&](const auto& target, auto point, auto name) { return runtime.capture_coordinate(target, point, name); },
            [&] { return runtime.trade_target(); },
            [&](const auto& target, auto stop) { return runtime.copy_trade_item(target, stop); },
            [&] { return runtime.load_main_window_size(); },
            [&](const auto& size) { runtime.save_main_window_size(size); },
            options.smoke,
        });
    } catch (const std::exception& error) {
        if (!options.log.empty()) std::ofstream(options.log, std::ios::binary | std::ios::app) << error.what() << '\n';
        if (!options.smoke) MessageBoxW(nullptr, wide(error.what()).c_str(), L"流放之路工具", MB_ICONERROR);
        return 1;
    }
}
