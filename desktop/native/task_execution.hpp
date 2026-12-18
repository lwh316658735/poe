#pragma once

#include "engine.hpp"
#include "flow_graph.hpp"

#include <chrono>
#include <cstdint>
#include <mutex>
#include <set>
#include <stop_token>

namespace poe {

struct Cancelled {};

void wait_for(std::stop_token stop, double seconds);

class InputSession {
public:
    InputSession(Platform& platform, std::function<void(const std::string&)> log);
    ~InputSession();
    void wait(std::stop_token stop, double seconds, bool require_focus = false) const;
    void hold(const std::string& key);
    void release(const std::string& key);
    bool holds(const std::string& key) const;
    void with_keys(std::initializer_list<std::string> keys, const std::function<void()>& perform);

private:
    Platform& platform_;
    std::function<void(const std::string&)> log_;
    std::set<std::string> keys_;
};

// The caller serializes clipboard access for the full copy operation.
std::string copy_game_item(Platform& platform, InputSession& input, std::stop_token stop,
    const std::function<void()>& check_target, std::chrono::milliseconds timeout, bool clear_before_copy);

class TaskExecution {
public:
    TaskExecution(Platform& platform, std::mutex& clipboard_mutex, Json documents, std::stop_token stop, Engine::Emit emit);
    Flow run(std::string_view id, bool subtask = false);

private:
    struct Task {
        Json value;
        std::optional<std::pair<int, int>> inventory_cell;
        std::uint64_t round = 1;
    };
    struct InventoryDestination {
        std::pair<int, int> position;
        std::pair<int, int> cell;
    };
    struct ItemSnapshot {
        std::string clipboard;
        Item item;
    };
    Flow run_cycles(Task& task, const std::function<Flow()>& execute);
    void validate_window(const Json& task) const;
    Flow action(const Step& step, Task& task, bool in_loop);
    Flow mouse_move(const Json& params);
    std::optional<std::pair<int, int>> item_position(std::string_view name, const WindowInfo& game) const;
    void use_item(const Json& params, Task& task, const ContinuousItemCheck& check = {},
        bool clear_before_copy = true);
    void apply_continuously(double interval, const ContinuousItemCheck& check,
        const std::function<void()>& verify_target, bool clear_before_copy);
    InventoryDestination inventory_destination(const Task& task, bool reset, std::pair<int, int> offset) const;
    void move_inventory(std::string_view type, const Json& params, Task& task);
    Flow reforge(const Json& params, bool in_loop);
    bool match_affixes(const Json& params, const ReadReforgeItem& read_updated_item = {});
    void click(const Json& params);
    void move_relative(int x, int y);
    bool find_quantity(const std::string& item);
    ItemDetection detect(ItemDetectionChecks checks);
    std::string copy_text_for_detection();
    std::string copy_item_with_retries(bool clear_before_copy);
    void clear_task_clipboard(const Task& task);
    std::string copy_item(double before = 0.05, const std::function<void()>& verify_target = {},
        std::chrono::milliseconds response_timeout = std::chrono::milliseconds(250), bool clear_before_copy = true);
    ItemSnapshot copy_confirmed_item(bool clear_before_copy, const std::function<void()>& verify_target,
        std::string_view previous = {}, const Json* fast_miss_conditions = nullptr);
    WindowInfo require_game(bool cursor_inside) const;
    void log(const std::string& message, int level = 3) const;

    Platform& platform_;
    std::mutex& clipboard_mutex_;
    Json documents_;
    std::stop_token stop_;
    Engine::Emit emit_;
    std::set<std::string> references_;
    int level_;
    InputSession input_;
};

}
