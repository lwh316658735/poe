#pragma once
#include "workflow.hpp"

#include <deque>
#include <map>
#include <mutex>

namespace poe {

class RuntimeEvents {
public:
    using Coordinates = std::map<std::pair<std::string, std::string>, Json>;
    struct Batch {
        std::deque<Json> messages;
        std::size_t dropped = 0;
        Coordinates coordinates;
        std::map<std::string, Json> latest;
    };

    void push(std::string name, Json data) {
        std::lock_guard lock(mutex_);
        if (name == "log.batch") {
            for (auto& message : data.at("messages")) {
                if (pending_.messages.size() == 512) {
                    pending_.messages.pop_front();
                    ++pending_.dropped;
                }
                pending_.messages.push_back(std::move(message));
            }
        } else if (name == "coordinate.updated") {
            const auto key = std::pair{text(data, "resolution"), text(data, "name")};
            pending_.coordinates[key] = std::move(data.at("position"));
        } else {
            const auto key = name == "config.changed" ? name + "/" + text(data, "document") : name;
            pending_.latest[key] = {{"event", name}, {"data", std::move(data)}};
        }
    }

    void discard_coordinate(const std::pair<std::string, std::string>& key) {
        std::lock_guard lock(mutex_);
        pending_.coordinates.erase(key);
    }

    Batch take() {
        Batch batch;
        std::lock_guard lock(mutex_);
        std::swap(pending_, batch);
        return batch;
    }

private:
    std::mutex mutex_;
    Batch pending_;
};

}
