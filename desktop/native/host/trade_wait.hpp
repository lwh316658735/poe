#pragma once

#include <chrono>
#include <condition_variable>
#include <mutex>
#include <stop_token>

namespace poe {

// 发送、等待响应和分块读取共用同一个截止时间，取消无需等网络回调。
class TradeWait {
public:
    using Clock = std::chrono::steady_clock;
    TradeWait(Clock::time_point deadline, std::stop_token stop) : deadline_(deadline), stop_(stop) {}

    void complete(unsigned status, unsigned bytes) {
        std::lock_guard lock(mutex_);
        status_ = status;
        bytes_ = bytes;
        ready_.notify_one();
    }

    bool wait(unsigned expected, unsigned& bytes) {
        std::unique_lock lock(mutex_);
        ready_.wait_until(lock, stop_, deadline_, [&] { return status_ != 0; });
        if (stop_.stop_requested() || Clock::now() >= deadline_ || status_ != expected) return false;
        bytes = bytes_;
        status_ = 0;
        return true;
    }

private:
    Clock::time_point deadline_;
    std::stop_token stop_;
    std::mutex mutex_;
    std::condition_variable_any ready_;
    unsigned status_ = 0;
    unsigned bytes_ = 0;
};

}
