#pragma once
#include "../workflow.hpp"
#include <deque>
#include <mutex>
#include <stop_token>

namespace poe {

// 监听线程只撤销启动凭据。已取出的请求和运行中的任务共享同一停止信号。
class ShortcutQueue {
public:
    static constexpr char cancel_coordinate_action[] = "cancelCoordinateCapture";
    struct Entry { Json event; std::stop_token interrupt; };

    void push(Json event) {
        std::lock_guard lock(mutex_);
        const auto action = text(event, "action");
        if (action == "stop" || pending_.size() >= 256) {
            cancel_locked();
            pending_.push_back({{{"action", "stop"}}, {}});
            return;
        }
        if (event.contains("capture") || action == cancel_coordinate_action) {
            pending_.push_back({std::move(event), {}});
            return;
        }
        auto& source = action == "left" ? left_ : action == "right" ? right_ : other_;
        if (text(event, "phase") == "up") {
            revoke(source);
            return;
        }
        pending_.push_back({std::move(event), source.get_token()});
    }

    std::deque<Entry> take() {
        std::deque<Entry> result;
        std::lock_guard lock(mutex_);
        result.swap(pending_);
        return result;
    }

    void cancel() {
        std::lock_guard lock(mutex_);
        cancel_locked();
    }

private:
    static void revoke(std::stop_source& source) {
        source.request_stop();
        source = std::stop_source{};
    }

    void cancel_locked() {
        // 采集完成和取消通知不启动任务，急停时仍需返回给等待中的界面。
        std::erase_if(pending_, [](const Entry& entry) {
            return entry.interrupt.stop_possible() || text(entry.event, "action") == "stop";
        });
        revoke(left_);
        revoke(right_);
        revoke(other_);
    }

    std::mutex mutex_;
    std::deque<Entry> pending_;
    std::stop_source left_, right_, other_;
};

}
