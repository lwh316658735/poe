#pragma once
#include "../ocr_settings.hpp"
#include "../workflow.hpp"
#include <deque>
#include <mutex>
#include <stop_token>

namespace poe {

enum class StopScope { all, except_flasks };

// 监听线程只撤销启动凭据。已取出的请求和运行中的任务共享同一停止信号。
class ShortcutQueue {
public:
    static constexpr char cancel_coordinate_action[] = "cancelCoordinateCapture";
    static constexpr char escape_action[] = "escape";
    struct Entry {
        Json event;
        std::stop_token interrupt;
        StopScope scope = StopScope::all;
    };

    void push(Json event) {
        std::lock_guard lock(mutex_);
        const auto action = text(event, "action");
        const bool overflow = pending_.size() >= max_pending;
        if (action == "stop" || action == escape_action || overflow) {
            const auto scope = action == escape_action && !overflow ? StopScope::except_flasks : StopScope::all;
            cancel_locked(scope);
            pending_.push_back({{{"action", "stop"}}, {}, scope});
            return;
        }
        if (event.contains("capture") || action == cancel_coordinate_action) {
            pending_.push_back({std::move(event), {}});
            return;
        }
        auto& source = source_for(action);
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
        cancel_locked(StopScope::all);
    }

private:
    static constexpr std::size_t max_pending = 256;

    std::stop_source& source_for(std::string_view action) {
        if (action == "left") return left_;
        if (action == "right") return right_;
        if (action == ocr::toggle_action) return flasks_;
        return other_;
    }

    static void revoke(std::stop_source& source) {
        source.request_stop();
        source = std::stop_source{};
    }

    void cancel_locked(StopScope scope) {
        revoke(left_);
        revoke(right_);
        revoke(other_);
        if (scope == StopScope::all) revoke(flasks_);
        // Esc 不撤销药剂启停请求，也不能覆盖已排队的全部停止。保留采集结果通知。
        std::erase_if(pending_, [scope](const Entry& entry) {
            if (entry.interrupt.stop_requested()) return true;
            return text(entry.event, "action") == "stop" &&
                (scope == StopScope::all || entry.scope == scope);
        });
    }

    std::mutex mutex_;
    std::deque<Entry> pending_;
    std::stop_source left_, right_, other_, flasks_;
};

}
