#include "engine.hpp"
#include "flask.hpp"
#include "flow_graph.hpp"
#include "task_execution.hpp"

#include <algorithm>
#include <atomic>
#include <mutex>
#include <thread>

namespace poe {
namespace {

struct Job {
    std::string kind;
    std::string id;
    std::shared_ptr<std::atomic<bool>> done = std::make_shared<std::atomic<bool>>(false);
    std::jthread worker;
};

constexpr auto trade_copy_timeout = std::chrono::milliseconds(250);
constexpr auto modifier_release_timeout = std::chrono::milliseconds(250);
constexpr double modifier_poll_seconds = 0.005;

Json timing_snapshot(const Json& task, bool guard) {
    return {{"key", text(task, "key")}, {"interval", integer(task, "interval")},
            {"active", task.is_object() && flag(task, "active", true)}, {"guard", guard}};
}

void run_timing(Platform& platform, const Json& config, std::stop_token stop) {
    if (!flag(config, "active")) throw std::runtime_error("定时任务未启用");
    const auto key = text(config, "key");
    const int interval = integer(config, "interval");
    if (interval <= 0 || key.empty()) throw std::runtime_error("定时任务的按键或间隔无效");
    const bool guard = flag(config, "guard", true);
    for (;;) {
        wait_for(stop, 0);
        platform.press(key, guard);
        wait_for(stop, interval / 1000.0);
    }
}

void run_clicker(Platform& platform, const Json& settings, const std::string& kind,
                 std::stop_token stop, const std::function<void(const std::string&)>& log) {
    const int interval = integer(settings, kind + "_click_interval", 20);
    if (interval <= 0) throw std::runtime_error("连点间隔必须大于零");
    InputSession input(platform, log);
    for (;;) {
        input.wait(stop, 0, true);
        if (kind == "left") input.hold("ctrl");
        platform.click(kind);
        input.wait(stop, interval / 1000.0, true);
    }
}

}

struct Engine::Impl {
    Emit emit;
    std::unique_ptr<Platform> platform;
    mutable std::mutex jobs_mutex;
    std::mutex clipboard_mutex;
    std::vector<std::unique_ptr<Job>> jobs;
    bool copying_trade_item = false;

    Impl(Emit callback, std::unique_ptr<Platform> input)
        : emit(std::move(callback)), platform(std::move(input)) {}

    Json state() const;
    void log(const std::string& value) const;
    void run(Job& job, Json docs, bool delayed, const std::vector<std::shared_ptr<std::atomic<bool>>>& previous, std::stop_token stop);
};

Json Engine::Impl::state() const {
    const std::lock_guard lock(jobs_mutex);
    auto running = Json::array();
    for (const auto& job : jobs) {
        if (*job->done) continue;
        running.push_back({{"kind", job->kind}, {"id", job->id}, {"stopping", job->worker.get_stop_token().stop_requested()}});
    }
    return {{"running", std::move(running)}};
}

void Engine::Impl::log(const std::string& value) const {
    emit("log.batch", {{"messages", Json::array({value})}});
}

void Engine::Impl::run(Job& job, Json docs, bool delayed,
                       const std::vector<std::shared_ptr<std::atomic<bool>>>& previous, std::stop_token stop) {
    try {
        for (const auto& retired : previous) while (!retired->load()) wait_for(stop, 0.01);
        const auto& settings = member(docs, "settings");
        if (delayed) wait_for(stop, std::max(0, integer(settings, "task_startup_delay", 500)) / 1000.0);
        if (job.kind == "reforge") {
            TaskExecution task(*platform, clipboard_mutex, std::move(docs), stop, emit);
            task.run(job.id);
        } else if (job.kind == "timing") {
            run_timing(*platform, docs, stop);
        } else {
            run_clicker(*platform, settings, job.kind, stop, [this](const auto& message) { log(message); });
        }
    } catch (const Cancelled&) {
        log("任务已停止");
    } catch (const std::exception& error) {
        log(std::string("任务已停止：") + error.what());
    }
    *job.done = true;
    // 界面使用任务事件作为刷新信号。线程标记结束后不再访问 Job。
    emit("task.state", Json::object());
}

Engine::Engine(Emit emit, std::unique_ptr<Platform> platform)
    : impl_(std::make_unique<Impl>(std::move(emit), std::move(platform))) {}

Engine::~Engine() { shutdown(); }

void Engine::shutdown() {
    stop_all();
    std::vector<std::unique_ptr<Job>> retired;
    {
        std::lock_guard lock(impl_->jobs_mutex);
        retired.swap(impl_->jobs);
    }
}

void Engine::start(std::string kind, std::string id, const Json& documents, bool delayed, std::stop_token interrupt) {
    if (interrupt.stop_requested()) return;
    if (kind != "left" && kind != "right" && kind != "timing" && kind != "reforge") throw std::runtime_error("未知任务类型");
    if ((kind == "timing" || kind == "reforge") && id.empty()) throw std::runtime_error("任务 ID 缺失");
    if (kind == "reforge") reject_removed_task_chain(member(member(documents, "reforge"), "tasks"), id);
    if (kind == "left" || kind == "right") id.clear();
    const auto& settings = member(documents, "settings");
    Json snapshot;
    if (kind == "timing") {
        snapshot = timing_snapshot(member(member(member(documents, "timing"), "tasks"), id),
            flag(settings, "timing_task_requires_poe_foreground", true));
    } else if (kind == "reforge") snapshot = documents;
    else snapshot = {{"settings", settings}};
    launch(std::move(kind), std::move(id), std::move(snapshot), delayed, interrupt);
    impl_->emit("task.state", Json::object());
}

void Engine::start_timing(const Json& documents, std::stop_token interrupt) {
    const bool guard = flag(member(documents, "settings"), "timing_task_requires_poe_foreground", true);
    // 启动期间 UI 线程独占配置。线程只带走本项参数，不持有配置引用。
    try {
        for (const auto& [id, task] : documents.at("timing").at("tasks").items()) {
            if (interrupt.stop_requested()) break;
            if (flag(task, "active", true) && !id.empty())
                launch("timing", id, timing_snapshot(task, guard), false, interrupt);
        }
    } catch (...) {
        stop("timing");
        throw;
    }
    impl_->emit("task.state", Json::object());
}

void Engine::launch(std::string kind, std::string id, Json snapshot, bool delayed, std::stop_token interrupt) {
    auto job = std::make_unique<Job>();
    job->kind = std::move(kind);
    job->id = std::move(id);
    std::vector<std::unique_ptr<Job>> retired;
    std::vector<std::shared_ptr<std::atomic<bool>>> previous;
    {
        std::lock_guard lock(impl_->jobs_mutex);
        if (impl_->copying_trade_item) throw std::runtime_error("正在读取物品，请稍后启动任务");
        for (auto it = impl_->jobs.begin(); it != impl_->jobs.end();) {
            if (*(*it)->done) {
                retired.push_back(std::move(*it));
                it = impl_->jobs.erase(it);
            } else {
                auto& other = **it++;
                if (other.kind == job->kind && other.id == job->id) return;
                if (other.kind == "reforge" && job->kind == "reforge") {
                    other.worker.request_stop();
                    previous.push_back(other.done);
                }
            }
        }
        auto* pointer = job.get();
        job->worker = std::jthread([engine = impl_.get(), pointer, docs = std::move(snapshot),
                                    delayed, previous = std::move(previous), interrupt](std::stop_token stop) mutable {
            std::stop_source cancel;
            const auto request = [&] { cancel.request_stop(); };
            std::stop_callback local(stop, request);
            std::stop_callback emergency(interrupt, request);
            engine->run(*pointer, std::move(docs), delayed, previous, cancel.get_token());
        });
        impl_->jobs.push_back(std::move(job));
    }
}

void Engine::stop(std::string_view kind, std::string_view id) {
    {
        std::lock_guard lock(impl_->jobs_mutex);
        for (auto& job : impl_->jobs) {
            if (job->kind == kind && (id.empty() || job->id == id)) job->worker.request_stop();
        }
    }
    impl_->emit("task.state", Json::object());
}

void Engine::stop_all() {
    {
        std::lock_guard lock(impl_->jobs_mutex);
        for (auto& job : impl_->jobs) job->worker.request_stop();
    }
    impl_->emit("task.state", Json::object());
}

Json Engine::state() const { return impl_->state(); }

WindowInfo Engine::game_window() const { return impl_->platform->game(); }

std::uintptr_t Engine::cached_game_at_cursor() const { return impl_->platform->cached_game_at_cursor(); }

bool Engine::press_flask(std::string_view key, const WindowInfo& target, std::stop_token stop,
                         std::chrono::steady_clock::time_point expires) {
    if (!flask::valid_key(key)) throw std::runtime_error("药剂按键只能选择 1–5");
    if (!target.available() || !target.foreground || stop.stop_requested()) return false;
    return impl_->platform->press_if(key, [&] {
        return game_window() == target && flask::Clock::now() < expires && !stop.stop_requested();
    });
}

Json Engine::window_status() const {
    const auto game = game_window();
    const auto [x, y] = impl_->platform->cursor();
    const auto inside = game.contains(x, y);
    return {
        {"available", game.available()}, {"foreground", game.foreground},
        {"width", game.width}, {"height", game.height}, {"resolution", game.resolution()},
        {"mouse_inside", inside}, {"x", game.available() ? Json(x - game.x) : Json()},
        {"y", game.available() ? Json(y - game.y) : Json()},
    };
}

WindowInfo Engine::prepare_coordinate_capture(std::string_view expected_resolution) const {
    if (!state().at("running").empty()) throw std::runtime_error("请先停止所有任务和连点，再采集坐标");
    if (!expected_resolution.empty() && !supported_resolution(expected_resolution)) {
        throw std::runtime_error("请先填写有效的分辨率（至少 800×600）或留空，再采集坐标");
    }
    const auto game = impl_->platform->game();
    if (!game.available()) {
        throw std::runtime_error("未找到可采集的 POE 窗口，请确认游戏已打开、未最小化且客户区至少为 800×600");
    }
    if (!expected_resolution.empty() && game.resolution() != expected_resolution) {
        throw std::runtime_error("当前 POE 分辨率为 " + game.resolution() + "，请切换到 " +
            std::string(expected_resolution) + " 后再采集坐标");
    }
    return game;
}

std::optional<TradeItemTarget> Engine::trade_target() const {
    const auto window = impl_->platform->game();
    const auto cursor = impl_->platform->cursor();
    if (!window.available() || !window.foreground || !window.contains(cursor.first, cursor.second)) return std::nullopt;
    return TradeItemTarget{window, cursor};
}

std::string Engine::copy_trade_item(const TradeItemTarget& target, std::stop_token stop) {
    {
        std::lock_guard lock(impl_->jobs_mutex);
        if (impl_->copying_trade_item || std::ranges::any_of(impl_->jobs, [](const auto& job) { return !*job->done; })) {
            throw std::runtime_error("请先停止正在运行的任务和连点，再读取物品");
        }
        impl_->copying_trade_item = true;
    }
    struct ReleaseCopy {
        Impl& engine;
        ~ReleaseCopy() { std::lock_guard lock(engine.jobs_mutex); engine.copying_trade_item = false; }
    } release{*impl_};
    auto& platform = *impl_->platform;
    const auto check_target = [&] {
        wait_for(stop, 0);
        // 触发时的坐标只用于定位浮窗，内容以这次 Ctrl+C 取得的文本为准。
        const auto current = platform.game();
        const auto& original = target.window;
        if (!current.available() || !current.foreground || current.handle != original.handle ||
            current.x != original.x || current.y != original.y ||
            current.width != original.width || current.height != original.height) {
            throw std::runtime_error("游戏窗口已变化或不在前台，请重新读取物品");
        }
    };
    const auto deadline = std::chrono::steady_clock::now() + modifier_release_timeout;
    while (platform.modifiers_pressed()) {
        check_target();
        if (std::chrono::steady_clock::now() >= deadline) throw std::runtime_error("请松开组合键后重试");
        wait_for(stop, modifier_poll_seconds);
    }
    std::lock_guard clipboard(impl_->clipboard_mutex);
    InputSession input(platform, [this](const auto& message) { impl_->log(message); });
    return copy_game_item(platform, input, stop, check_target, trade_copy_timeout, false);
}

Json Engine::capture_coordinate(const WindowInfo& target, ScreenPoint point) const {
    const auto game = impl_->platform->game();
    if (!game.available() || game.handle != target.handle) throw std::runtime_error("POE 窗口已变化，请重新采集坐标");
    if (game.width != target.width || game.height != target.height) {
        throw std::runtime_error("POE 分辨率已变化，请重新采集坐标");
    }
    if (!game.contains(point.x, point.y)) throw std::runtime_error("请在 POE 游戏画面内采集坐标");
    return {{"x", point.x - game.x}, {"y", point.y - game.y}, {"resolution", game.resolution()}};
}

}
