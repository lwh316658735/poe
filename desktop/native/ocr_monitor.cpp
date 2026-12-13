#include "ocr_monitor.hpp"

#include <algorithm>
#include <chrono>

namespace poe::ocr {
namespace {

using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
constexpr auto focus_interval = 100ms, calibration_interval = 100ms, calibration_timeout = 20000ms;

Json status(std::string_view mode, std::string_view message) {
    const auto now = std::chrono::system_clock::now().time_since_epoch();
    return {{"mode", mode}, {"message", message}, {"timestamp", std::chrono::duration_cast<std::chrono::milliseconds>(now).count()},
            {"readings", Json::array()}};
}

Json reading_data(const Reading& reading, const flask::State& action, const flask::Rule& rule) {
    Json data{{"status", reading.status}, {"raw", reading.raw},
        {"value", reading.value ? Json(*reading.value) : Json()},
        {"maximum", reading.maximum ? Json(*reading.maximum) : Json()},
        {"percent", reading.value && reading.maximum && *reading.maximum > 0
            ? Json(100.0 * *reading.value / *reading.maximum) : Json()},
        {"key", rule.key}, {"action", action.status}, {"cooldownMs", action.remaining.count()},
        {"score", reading.score ? Json(*reading.score) : Json()}};
    if (action.last_sent) {
        const auto sent = std::chrono::system_clock::now().time_since_epoch() - (Clock::now() - *action.last_sent);
        data["lastSentAt"] = std::chrono::duration_cast<flask::Milliseconds>(sent).count();
    }
    return data;
}

std::optional<Reading> read_region(const WindowInfo& game, const Profile& profile, std::size_t i, Capture& capture) {
    const auto& region = profile.regions.at(i);
    if (!region) return {};
    try {
        return recognize(profile, i, capture(game, region->bounds));
    } catch (const std::exception& error) {
        return Reading{error.what(), {}, {}, {}};
    }
}

bool same_target(const WindowInfo& game, const WindowInfo& target) {
    return game.available() && game.handle == target.handle && game.width == target.width && game.height == target.height;
}

std::size_t region_index(const Json& params) {
    const auto& index = member(params, "index");
    if (!index.is_number_integer() || (index != 0 && index != 1)) throw std::runtime_error("请选择识别区域");
    return index.get<std::size_t>();
}

const Json& profiles(const Json& settings) {
    const auto& result = member(settings, setting);
    if (!result.is_null() && !result.is_object()) throw std::runtime_error("数字识别配置格式无效");
    return result;
}

}

Monitor::Monitor(Game game, Save save, Emit emit, Press press, Open open)
    : game_(std::move(game)), save_(std::move(save)), emit_(std::move(emit)), press_(std::move(press)), open_(std::move(open)),
      state_(status("idle", "未开始")), worker_([this](std::stop_token stop) { work(stop); }) {}

Monitor::~Monitor() {
    worker_.request_stop();
    wake_.notify_all();
    worker_.join();
}

void Monitor::publish(Json state) {
    state_ = std::move(state);
    emit_(state_);
}

void Monitor::stop() {
    if (!active_) return;
    active_->cancel.request_stop();
    {
        std::lock_guard lock(mutex_);
        active_.reset();
        pending_.reset();
    }
    wake_.notify_all();
    publish(status("idle", "已停止"));
}

void Monitor::start(Job job) {
    const bool learning = job.calibration.has_value();
    {
        std::lock_guard lock(mutex_);
        active_ = std::make_shared<Job>(std::move(job));
    }
    wake_.notify_all();
    publish(learning ? status("calibrating", "请在 20 秒内切回游戏，保持数字稳定") : status("running", "等待游戏前台"));
}

void Monitor::commit(const Json& settings, const WindowInfo& game, const Profile& profile) {
    auto all = profiles(settings);
    const auto key = game.resolution();
    all[key] = store_profile(member(all, key), profile);
    save_(Json{{setting, std::move(all)}});
}

void Monitor::toggle(const Json& settings, std::stop_token interrupt) {
    if (interrupt.stop_requested()) return;
    if (active_) {
        if (!active_->calibration) stop();
        return;
    }
    try {
        const auto game = game_();
        if (!game.available()) throw std::runtime_error("请先打开 POE 并保持窗口可见");
        auto profile = load_profile(member(profiles(settings), game.resolution()), game);
        if (std::ranges::none_of(profile.regions, [](const auto& area) { return area.has_value(); })) {
            throw std::runtime_error("请先在「自动药剂」框选生命或魔力区域");
        }
        start({game, std::move(profile), {}, {}, flask::load(settings), interrupt});
    } catch (const std::exception& error) {
        auto result = status("idle", error.what());
        result["startFailed"] = true;
        publish(std::move(result));
    }
}

Json Monitor::command(std::string_view method, const Json& params, const Json& settings) {
    if (method == "ocr.stop") { stop(); return state_; }
    if (method == "ocr.state") return state_;
    const auto game = game_();
    if (!game.available() || game.resolution() != text(params, "resolution")) {
        throw std::runtime_error("请检查 POE 窗口和当前分辨率");
    }
    auto profile = load_profile(member(profiles(settings), game.resolution()), game);
    if (method == "ocr.profile") return describe(profile);
    if (active_) throw std::runtime_error("请先停止自动药剂或校准");
    if (method == "ocr.region") {
        profile.regions[region_index(params)] = Region{read_rect(params, game), {}};
    } else if (method == "ocr.reset") {
        profile.glyphs.clear();
        for (auto& region : profile.regions) if (region) region->ink.reset();
    } else if (method == "ocr.calibrate") {
        const auto index = region_index(params);
        const auto label = text(params, "label");
        if (!profile.regions[index]) throw std::runtime_error("请先框选识别区域");
        if (!parse_amount(label)) throw std::runtime_error("请输入整数或当前值/上限，例如 746/2,407");
        start({game, std::move(profile), index, label});
        return state_;
    } else throw std::runtime_error("未知数字识别命令");
    commit(settings, game, profile);
    publish(status("idle", method == "ocr.reset" ? "已恢复自动识别" : "区域已保存，切回游戏按快捷键开始"));
    return describe(profile);
}

void Monitor::poll(const Json& settings) {
    std::optional<Update> update;
    {
        std::lock_guard lock(mutex_);
        if (!pending_) return;
        update = std::exchange(pending_, std::nullopt);
    }
    if (update->calibrated) {
        try {
            if (!same_target(game_(), active_->target)) throw std::runtime_error("游戏窗口已变化，请重新校准");
            commit(settings, active_->target, *update->calibrated);
        } catch (const std::exception& error) {
            update->state = status("idle", std::string("校准未保存：") + error.what());
        }
    }
    if (text(update->state, "mode") == "idle") {
        std::lock_guard lock(mutex_);
        active_.reset();
        wake_.notify_all();
    }
    publish(std::move(update->state));
}

void Monitor::work(std::stop_token stop) {
    while (!stop.stop_requested()) {
        std::unique_lock lock(mutex_);
        if (!wake_.wait(lock, stop, [&] { return active_ != nullptr; })) break;
        const auto job = active_;
        lock.unlock();
        try {
            run(stop, job);
        } catch (const std::exception& error) {
            std::lock_guard guard(mutex_);
            if (active_ == job) {
                // 输入异常可能发生在按下与释放之间，保留暂停原因，禁止后台自动重试。
                auto failure = job->calibration ? status("idle", error.what()) :
                    status("paused", std::string("已暂停，") + error.what() + "。请停止后重新开启");
                if (job->calibration) failure["startFailed"] = true;
                pending_ = Update{std::move(failure), {}};
            }
        }
        lock.lock();
        wake_.wait(lock, stop, [&] { return active_ != job; });
    }
}

void Monitor::run(std::stop_token stop, const std::shared_ptr<Job>& job) {
    const auto cancel = [&] { job->cancel.request_stop(); };
    std::stop_callback shutdown(stop, cancel);
    std::stop_callback emergency(job->interrupt, cancel);
    const auto token = job->cancel.get_token();
    Session session{open_(), flask::Controller(job->settings)};
    const auto deadline = Clock::now() + calibration_timeout;
    const auto interval = job->calibration ? calibration_interval : job->settings.interval;
    auto next = Clock::now();
    while (!token.stop_requested()) {
        const auto now = Clock::now();
        if (job->calibration && now >= deadline) throw std::runtime_error("校准超时，请重新采集");
        const auto game = game_();
        // Long sampling intervals must not leave old readings visible after a focus change.
        if (now >= next || game != session.last_window) {
            auto update = sample(*job, session, game);
            next = now + (session.last_window ? interval : focus_interval);
            const bool finished = text(update.state, "mode") == "idle";
            std::lock_guard lock(mutex_);
            if (active_ != job || token.stop_requested()) break;
            pending_ = std::move(update);
            if (finished) return;
        }
        std::unique_lock lock(mutex_);
        if (wake_.wait_until(lock, token, std::min(next, now + focus_interval), [&] { return active_ != job; })) return;
    }
    std::lock_guard lock(mutex_);
    if (active_ == job) pending_ = Update{status("idle", "已停止"), {}};
}

Monitor::Update Monitor::sample(const Job& job, Session& session, const WindowInfo& game) const {
    auto paused = [&](std::string_view message) -> Update {
        session.samples.clear();
        session.last_window.reset();
        session.controller.reset_confirmations();
        return {job.calibration ? status("calibrating", "请切回游戏并保持数值稳定") :
            status("paused", message), {}};
    };
    if (game.available() && !same_target(game, job.target)) {
        if (job.calibration) return {status("idle", "窗口或分辨率已变化，请重新校准"), {}};
        // 窗口切换和调整尺寸时只暂停，不把原区域应用到另一个窗口或分辨率。
        if (game.handle != job.target.handle) return paused("已暂停，等待原 POE 窗口。切换客户端请停止后重新开启");
        return paused("已暂停，等待恢复 " + job.target.resolution() + " 分辨率");
    }
    if (!game.available() || !game.foreground) return paused("已暂停，等待 POE 回到前台");
    if (session.last_window && game != session.last_window) {
        session.samples.clear();
        session.controller.reset_confirmations();
    }
    session.last_window = game;
    const auto captured = Clock::now();
    flask::Readings readings;
    if (job.calibration) {
        session.samples.push_back(session.capture(game, job.profile.regions[*job.calibration]->bounds));
    } else {
        for (std::size_t i = 0; i < job.profile.regions.size(); ++i) {
            readings[i] = read_region(game, job.profile, i, session.capture);
        }
    }
    if (game_() != game || job.cancel.stop_requested()) return paused("已暂停，等待游戏窗口稳定");
    if (!job.calibration) return {process(job, session, game, readings, captured), {}};
    if (session.samples.size() == sample_count) {
        auto profile = calibrate(job.profile, *job.calibration, job.label, session.samples);
        return {status("idle", "校准已保存"), std::move(profile)};
    }
    return {status("calibrating", "正在采集字形"), {}};
}

Json Monitor::process(const Job& job, Session& session, const WindowInfo& game, const flask::Readings& readings,
                      Clock::time_point captured) const {
    const auto expires = captured + job.settings.expiry();
    const auto actions = session.controller.process(readings, captured, [&](std::string_view key) {
        if (job.cancel.stop_requested() || game_() != game) return false;
        return press_(key, game, job.cancel.get_token(), expires);
    });
    if (game_() != game) {
        session.last_window.reset();
        session.controller.reset_confirmations();
        return status("paused", "已暂停，等待游戏窗口稳定");
    }
    if (Clock::now() >= expires) {
        session.controller.reset_confirmations();
        return status("running", "读数失效，等待重新采集");
    }
    auto state = status("running", "自动药剂运行中");
    state["expiryMs"] = job.settings.expiry().count();
    for (std::size_t i = 0; i < readings.size(); ++i) {
        state["readings"].push_back(readings[i] ? reading_data(*readings[i], actions[i], job.settings.rules[i]) : Json());
    }
    return state;
}

}
