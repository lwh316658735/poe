#pragma once

#include "flask.hpp"
#include "ocr_profile.hpp"

#include <condition_variable>
#include <mutex>
#include <thread>

namespace poe::ocr {

using Capture = std::function<Image(const WindowInfo&, Rect)>;
Capture screen_capture();

class Monitor {
public:
    using Game = std::function<WindowInfo()>;
    using Save = std::function<void(const Json&)>;
    using Emit = std::function<void(const Json&)>;
    using Open = std::function<Capture()>;
    using Press = std::function<bool(std::string_view, const WindowInfo&, std::stop_token, flask::Clock::time_point)>;

    Monitor(Game game, Save save, Emit emit, Press press, Open open = screen_capture);
    ~Monitor();
    // Public calls, including configuration commits, belong to the host UI thread.
    Json command(std::string_view method, const Json& params, const Json& settings);
    const Json& state() const { return state_; }
    void poll(const Json& settings);
    void toggle(const Json& settings, std::stop_token interrupt = {});
    bool active() const { return active_ != nullptr; }
    bool calibrating() const { return active_ && active_->calibration.has_value(); }
    void stop();

private:
    struct Job {
        WindowInfo target;
        Profile profile;
        std::optional<std::size_t> calibration;
        std::string label;
        flask::Settings settings{};
        std::stop_token interrupt{};
        std::stop_source cancel{};
    };
    struct Session {
        Capture capture;
        flask::Controller controller;
        std::vector<Image> samples{};
        std::optional<WindowInfo> last_window{};
    };
    struct Update {
        Json state;
        std::optional<Profile> calibrated;
    };
    Game game_;
    Save save_;
    Emit emit_;
    Press press_;
    Open open_;
    Json state_;
    std::mutex mutex_;
    std::condition_variable_any wake_;
    std::shared_ptr<Job> active_;
    std::optional<Update> pending_;
    std::jthread worker_;

    void publish(Json state);
    void start(Job job);
    void commit(const Json& settings, const WindowInfo& game, const Profile& profile);
    void work(std::stop_token stop);
    void run(std::stop_token stop, const std::shared_ptr<Job>& job);
    Update sample(const Job& job, Session& session, const WindowInfo& game) const;
    Json process(const Job& job, Session& session, const WindowInfo& game, const flask::Readings& readings,
                 flask::Clock::time_point captured) const;
};

}
