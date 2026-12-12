#pragma once

#include <algorithm>
#include <cstdint>
#include <map>
#include <stdexcept>
#include <string>

namespace poe {

// UI 线程记账。只读缓冲区等脚本释放回执，可写缓冲区等后台校验结束。
class TransferBudget {
public:
    static constexpr std::size_t capacity = 512ull * 1024 * 1024;

    std::string reserve(std::size_t size) {
        if (!size || size > capacity - active_ || pending_.size() >= 4)
            throw std::runtime_error("资源传输已达到上限，请稍后重试");
        auto id = std::to_string(++next_);
        pending_.emplace(id, size);
        active_ += size;
        peak_ = std::max(peak_, active_);
        return id;
    }

    void release(const std::string& id) {
        auto entry = pending_.extract(id);
        if (entry) active_ -= entry.mapped();
    }
    std::size_t active() const { return active_; }
    std::size_t peak() const { return peak_; }

private:
    std::map<std::string, std::size_t> pending_;
    std::uint64_t next_ = 0;
    std::size_t active_ = 0;
    std::size_t peak_ = 0;
};

}
