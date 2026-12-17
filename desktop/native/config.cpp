#include "config.hpp"
#include "flask.hpp"
#include "map_analysis.hpp"
#include "ocr_settings.hpp"
#include "trade_settings.hpp"
#include "flow_graph.hpp"
#include "resolution.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <fstream>
#include <limits>
#include <set>
#include <stdexcept>
#include <utility>
#ifdef _WIN32
#include <windows.h>
#endif

namespace poe {
namespace {

namespace fs = std::filesystem;
constexpr std::array files{
    std::pair{"settings", "应用设置.json"},
    std::pair{"coordinates", "物品坐标.json"},
    std::pair{"timing", "定时任务.json"},
    std::pair{"reforge", "洗练任务.json"},
    std::pair{"inventory", "背包默认配置.json"},
};
constexpr std::uintmax_t max_json_bytes = 32 * 1024 * 1024;
constexpr double max_panel_transparency = 80.0;

fs::path filename(std::string_view name) {
    for (const auto& [key, file] : files) {
        if (name == key) {
            const auto* first = reinterpret_cast<const char8_t*>(file);
            return fs::path(std::u8string(first, first + std::char_traits<char>::length(file)));
        }
    }
    throw std::runtime_error("未知配置类别");
}

Json defaults() {
    Json documents = {
        {"settings", {
            {"log_level", 3}, {"window_topmost", false}, {"left_hotkey", "f1"},
            {"right_hotkey", "f2"}, {"task_control_hotkey", ""}, {"reforge_hotkey", ""},
            {ocr::hotkey_setting, ocr::default_hotkey},
            {map_analysis_hotkey_setting, default_map_analysis_hotkey},
            {"show_task_panel", true},
            {"task_panel_x", 10}, {"task_panel_y", 10}, {"task_panel_transparency", 0}, {"task_startup_delay", 500},
            {"timing_task_requires_poe_foreground", true}, {"prompt_on_close", true},
            {"minimize_to_tray_on_close", false}, {"game_resource_directory", ""},
            {trade_league_setting, permanent_trade_league}, {trade_hotkey_setting, default_trade_hotkey},
        }},
        {"coordinates", Json::object()},
        {"timing", {{"task_counter", 0}, {"tasks", Json::object()}}},
        {"reforge", {{"task_counter", 0}, {"tasks", Json::object()}}},
        {"inventory", {{"cell_size", 30}, {"width", 12}, {"height", 5}, {"first_slot_x", -1}, {"first_slot_y", -1}}},
    };
    documents["settings"].update(flask::defaults());
    return documents;
}

Json read_json(const fs::path& file) {
    if (!fs::is_regular_file(file)) throw std::runtime_error("配置文件不存在");
    if (fs::file_size(file) > max_json_bytes) throw std::runtime_error("配置文件超过 32 MiB，请先备份并缩小文件");
    std::ifstream input(file, std::ios::binary);
    if (!input) throw std::runtime_error("无法打开配置文件");
    auto result = Json::parse(input);
    if (!result.is_object()) throw std::runtime_error("配置文件须包含 JSON 对象");
    return result;
}

fs::path staging_path(const fs::path& path) {
    static std::atomic<unsigned long long> sequence{0};
    const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    auto result = path;
    result += ".poe-" + std::to_string(stamp) + "-" + std::to_string(++sequence);
    return result;
}

void write_atomic(const fs::path& file, std::string_view value) {
    const auto temp = staging_path(file);
    try {
        std::ofstream output(temp, std::ios::binary);
        output.exceptions(std::ios::failbit | std::ios::badbit);
        output.write(value.data(), static_cast<std::streamsize>(value.size()));
        output.close();
#ifdef _WIN32
        if (!MoveFileExW(temp.c_str(), file.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
            throw std::runtime_error("无法替换配置文件");
        }
#else
        fs::rename(temp, file);
#endif
    } catch (...) {
        std::error_code ignored;
        fs::remove(temp, ignored);
        throw;
    }
}

void write_json(const fs::path& file, const Json& value) {
    const auto bytes = value.dump(2) + '\n';
    if (bytes.size() > max_json_bytes) {
        throw std::runtime_error("保存后配置超过 32 MiB（" + std::to_string(bytes.size()) + " 字节），已保留原文件");
    }
    write_atomic(file, bytes);
}

fs::path window_size_path(const fs::path& directory) {
    auto path = directory.lexically_normal();
    if (!path.has_filename() && path.has_relative_path()) path = path.parent_path();
    // Layout is written independently, including before the first config import.
    path += ".window-size.json";
    return path;
}

int window_dimension(const Json& value) {
    if (!value.is_number_integer() || value.get<double>() <= 0 || value.get<double>() > std::numeric_limits<int>::max()) {
        throw std::runtime_error("窗口宽高须为正整数");
    }
    return value.get<int>();
}

void validate_task(Json& task, std::string_view id, bool require_structure) {
    if (!task.is_object() || text(task, "name").empty()) throw std::runtime_error("洗练任务缺少名称");
    if (!task.contains("id")) task["id"] = id;
    if (task.at("id").is_number_integer()) task["id"] = task.at("id").dump();
    if (text(task, "id") != id) throw std::runtime_error("任务 ID 与配置索引不一致");
    if (task.contains("flow_graph")) {
        compile_graph(task.at("flow_graph"));
        // Older builds can still load the task index, but cannot execute a graph as a sequence.
        task["execution_steps"] = Json::array();
    } else {
        auto steps = migrate_steps(member(task, "execution_steps"));
        if (require_structure) compile_steps(steps);
        task["execution_steps"] = std::move(steps);
    }
    if (!task.contains("is_subtask")) task["is_subtask"] = false;
    task["running"] = false;
    task["status"] = "已停止";
}

Json normalized(std::string_view key, Json value, bool require_structure) {
    if (!value.is_object()) throw std::runtime_error("配置必须是对象");
    if (key == "timing" || key == "reforge") {
        if (!value.contains("task_counter")) value["task_counter"] = 0;
        if (!value.contains("tasks")) value["tasks"] = Json::object();
        if (!value.at("tasks").is_object()) throw std::runtime_error("任务集合必须是对象");
        for (auto& [id, task] : value["tasks"].items()) {
            if (key == "reforge") validate_task(task, id, require_structure);
            else {
                if (!task.is_object()) throw std::runtime_error("定时任务格式无效");
                if (!task.contains("id")) task["id"] = integer(Json{{"id", id}}, "id");
                if (!task.contains("interval")) task["interval"] = 50;
                if (!task.contains("active")) task["active"] = true;
                task["running"] = false;
                task["status"] = "已停止";
            }
        }
    }
    if (key == "settings" || key == "inventory") {
        auto merged = defaults().at(std::string(key));
        merged.update(value);
        if (key == "settings") {
            const auto transparency = number(merged, "task_panel_transparency");
            merged["task_panel_transparency"] = static_cast<int>(std::clamp(transparency, 0.0, max_panel_transparency));
        }
        return merged;
    }
    return value;
}

void validate_coordinate_resolutions(const Json& next, const Json& previous) {
    for (const auto& [key, group] : next.items()) {
        if (key == "default" || supported_resolution(key)) continue;
        if (!previous.contains(key) || group != previous.at(key)) {
            throw std::runtime_error("物品坐标分辨率须使用宽x高格式，且至少为 800×600：" + key);
        }
    }
}

void validate_task_resolutions(const Json& next, const Json& previous) {
    const auto& previous_tasks = previous.at("tasks");
    for (const auto& [id, task] : next.at("tasks").items()) {
        const auto& resolution = member(task, "resolution");
        if (resolution == member(member(previous_tasks, id), "resolution")) continue;
        if (resolution.is_null()) continue;
        if (resolution.is_string()) {
            const auto& value = resolution.get_ref<const std::string&>();
            if (value.empty() || value == "未知" || supported_resolution(value)) continue;
        }
        throw std::runtime_error("任务分辨率须使用宽x高格式，且至少为 800×600。可留空");
    }
}

Json read_documents(const fs::path& directory) {
    auto data = defaults();
    for (const auto& [name, _] : files) {
        const auto path = directory / filename(name);
        if (!fs::exists(path)) continue;
        try {
            data[name] = normalized(name, read_json(path), false);
        } catch (const std::exception& error) {
            throw std::runtime_error(std::string(name) + " 配置读取失败：" + error.what());
        }
    }
    return data;
}

}

void write_text_file(const fs::path& file, std::string_view contents) { write_atomic(file, contents); }

ConfigStore::ConfigStore(std::filesystem::path directory)
    : directory_(std::move(directory)), documents_(read_documents(directory_)) {}

std::optional<MainWindowSize> ConfigStore::load_main_window_size() const {
    const auto path = window_size_path(directory_);
    if (!fs::exists(path)) return {};
    const auto value = read_json(path);
    return MainWindowSize{window_dimension(member(value, "width")), window_dimension(member(value, "height")),
        flag(value, "maximized")};
}

void ConfigStore::save_main_window_size(const MainWindowSize& size) const {
    if (size.width <= 0 || size.height <= 0) throw std::runtime_error("窗口宽高须为正整数");
    const auto path = window_size_path(directory_);
    if (path.has_parent_path()) fs::create_directories(path.parent_path());
    write_json(path, {{"width", size.width}, {"height", size.height}, {"maximized", size.maximized}});
}

// 版本只在当前进程内有效。删除的键保留版本，避免旧编辑会话把它重新写回。
void ConfigStore::record_changes(std::string_view document, const Json& next) {
    const auto revision = versions_.at(document).get<std::uint64_t>() + 1;
    const auto& before = documents_.at(document);
    const auto compare = [&](const std::string& group, const Json& a, const Json& b) {
        for (const auto& [id, value] : a.items())
            if (!b.contains(id) || member(b, id) != value) modified_[{group, id}] = revision;
        for (const auto& [id, value] : b.items())
            if (!a.contains(id)) modified_[{group, id}] = revision;
    };
    if (document == "timing" || document == "reforge") {
        compare(std::string(document), before.at("tasks"), next.at("tasks"));
    } else if (document == "coordinates") {
        for (const auto& [resolution, entries] : next.items())
            compare("coordinates/" + resolution, member(before, resolution), entries);
        for (const auto& [resolution, entries] : before.items())
            if (!next.contains(resolution)) compare("coordinates/" + resolution, entries, Json::object());
    }
    versions_.at(document) = revision;
}

Json ConfigStore::changed_document(const Json& change) const {
    const auto name = text(change, "document");
    const auto op = text(change, "op");
    const auto id = text(change, "id");
    const auto resolution = text(change, "resolution");
    const bool coordinate = name == "coordinates";
    const bool tasks = name == "timing" || name == "reforge";
    const bool clear = name == "timing" && op == "clear";
    if (!tasks && !coordinate && name != "inventory") throw std::runtime_error("未知配置");
    if (!member(change, "version").is_number_integer()) throw std::runtime_error("配置版本缺失");
    const auto revision = change.at("version").get<std::uint64_t>();
    const auto current = versions_.at(name).get<std::uint64_t>();
    const auto key = Entry{coordinate ? "coordinates/" + resolution : name, id};
    const auto last = modified_.find(key);
    if (revision > current || ((clear || name == "inventory") && revision != current) ||
        (last != modified_.end() && last->second > revision))
        throw std::runtime_error("配置已更新，已保留当前草稿。请核对最新内容后重新编辑。");
    const auto& value = member(change, "value");
    if (name == "inventory" && op == "replace" && value.is_object()) return value;
    auto next = documents_.at(name);
    if (clear) { next["tasks"] = Json::object(); return next; }
    if ((!coordinate && !tasks) || id.empty() || (op != "put" && op != "remove"))
        throw std::runtime_error("无效的配置修改");
    if (coordinate && resolution.empty()) throw std::runtime_error("缺少分辨率");
    if (coordinate && !next.contains(resolution)) {
        const auto& initial = member(change, "initial");
        if (!initial.is_null() && !initial.is_object()) throw std::runtime_error("初始坐标组格式无效");
        for (const auto& [item, position] : initial.items()) {
            if (item.empty() || position != Json::array({0, 0})) throw std::runtime_error("初始坐标须为零");
        }
        next[resolution] = initial.is_object() ? initial : Json::object();
    }
    auto& entries = next.at(coordinate ? resolution : "tasks");
    if (op == "remove") entries.erase(id);
    else {
        if (coordinate && (!value.is_array() || value.size() != 2 || !value[0].is_number() || !value[1].is_number()))
            throw std::runtime_error("坐标格式无效");
        if (tasks && (!value.is_object() || (name == "timing" && member(value, "id").dump() != id)))
            throw std::runtime_error("任务 ID 与配置索引不一致");
        if (tasks) next["task_counter"] = std::max(integer(next, "task_counter"), integer(change, "id"));
        entries[id] = value;
    }
    return next;
}

void ConfigStore::save(std::string_view document, Json value) {
    const auto file = filename(document);
    auto checked = normalized(document, std::move(value), true);
    // Legacy values pass through unchanged when saving other settings in the same document.
    if (document == "coordinates") validate_coordinate_resolutions(checked, documents_.at("coordinates"));
    if (document == "reforge") validate_task_resolutions(checked, documents_.at("reforge"));
    fs::create_directories(directory_);
    write_json(directory_ / file, checked);
    record_changes(document, checked);
    documents_[std::string(document)] = std::move(checked);
}

const Json& ConfigStore::update_settings(const Json& changes) {
    if (!changes.is_object()) throw std::runtime_error("应用设置改动须为 JSON 对象");
    if (changes.contains(trade_league_setting)) {
        const auto league = text(changes, trade_league_setting);
        if (league != permanent_trade_league && league != seasonal_trade_league) throw std::runtime_error("查价区服无效");
    }
    auto settings = documents_.at("settings");
    settings.update(changes);
    if (flask::changes_settings(changes)) flask::load(settings);
    if (settings != documents_.at("settings")) save("settings", std::move(settings));
    return documents_.at("settings");
}

std::string ConfigStore::import_task(const fs::path& source) {
    auto task = read_json(source);
    auto doc = documents_.at("reforge");
    auto& tasks = doc.at("tasks");
    auto counter = static_cast<long long>(std::max(0, integer(doc, "task_counter")));
    std::string id;
    do {
        id = std::to_string(++counter);
    } while (tasks.contains(id));
    auto name = text(task, "name");
    if (name.empty()) throw std::runtime_error("导入的任务缺少名称");
    std::set<std::string> names;
    for (const auto& entry : tasks) names.insert(text(entry, "name"));
    for (int index = 2; names.contains(text(task, "name")); ++index) {
        task["name"] = name + " (" + std::to_string(index) + ")";
    }
    task["id"] = id;
    task["running"] = false;
    tasks[id] = std::move(task);
    doc["task_counter"] = counter;
    save("reforge", std::move(doc));
    return id;
}

void ConfigStore::export_task(std::string_view id, const fs::path& target) const {
    const auto& task = member(documents_.at("reforge").at("tasks"), id);
    if (task.is_null()) throw std::runtime_error("找不到要导出的任务");
    auto exported = task;
    exported["running"] = false;
    write_json(target, exported);
}

}
