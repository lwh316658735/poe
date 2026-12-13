#pragma once

#include "../workflow.hpp"

namespace poe::panel {

inline bool allowed(std::string_view method, const Json& params) {
    if (method == "app.get" || method == "app.ready" || method == "task.stopAll") return true;
    if (text(params, "id").empty()) return false;
    return method == "task.select" || method == "shell.editTask" ||
        (method == "task.stop" && text(params, "kind") == "reforge");
}

inline Json tasks(const Json& all) {
    auto result = Json::array();
    for (const auto& [id, task] : all.items()) {
        if (!flag(task, "is_subtask")) result.push_back({{"id", id}, {"name", text(task, "name")}});
    }
    return result;
}

inline Json window(const Json& data) {
    return {{"available", flag(data, "available")}, {"foreground", flag(data, "foreground")},
        {"width", integer(data, "width")}, {"height", integer(data, "height")}};
}

inline Json runtime(const Json& data) {
    auto jobs = Json::array();
    for (const auto& job : data.at("running")) {
        if (text(job, "kind") == "reforge") jobs.push_back({{"kind", "reforge"}, {"id", text(job, "id")}});
    }
    return {{"running", std::move(jobs)}};
}

inline Json ocr_state(const Json& data) {
    auto readings = Json::array();
    for (const auto& item : member(data, "readings")) {
        if (item.is_null()) { readings.push_back(nullptr); continue; }
        auto reading = Json::object();
        for (const auto* key : {"value", "maximum", "percent", "status", "action", "key", "cooldownMs", "lastSentAt"}) {
            if (item.contains(key)) reading[key] = item.at(key);
        }
        readings.push_back(std::move(reading));
    }
    return {{"mode", text(data, "mode")}, {"message", text(data, "message")}, {"startFailed", flag(data, "startFailed")},
        {"timestamp", member(data, "timestamp")}, {"expiryMs", member(data, "expiryMs")}, {"readings", std::move(readings)}};
}

inline Json event(const Json& message) {
    const auto name = text(message, "event");
    const auto& data = message.at("data");
    if (name == "task.selection") return {{"v", 1}, {"event", name}};
    if (name == "config.changed" && text(data, "document") == "reforge")
        return {{"v", 1}, {"event", "config.changed"}, {"data", {{"document", "reforge"}}}};
    if (name == "task.state") return {{"v", 1}, {"event", name}, {"data", runtime(data)}};
    if (name == "ocr.state") return {{"v", 1}, {"event", name}, {"data", ocr_state(data)}};
    if (name == "window.status") return {{"v", 1}, {"event", name}, {"data", window(data)}};
    return nullptr;
}

}
