#include "task_execution.hpp"

#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <cctype>
#include <cmath>
#include <limits>
#include <map>

namespace poe {
namespace {

constexpr auto clipboard_open_timeout = std::chrono::milliseconds(250);
constexpr double clipboard_poll_seconds = 0.005;
constexpr auto item_copy_timeout = std::chrono::milliseconds(80);
constexpr double item_copy_retry_gap_seconds = 0.01;
constexpr int detection_copy_attempts = 3;
constexpr auto item_confirmation_timeout = std::chrono::milliseconds(500);

bool has_text(const std::string& value) {
    return value.find_first_not_of(" \r\n\t") != std::string::npos;
}

std::string click_button(const Json& params) {
    const auto value = text(params, "click_type", "左键点击");
    if (value == "右键点击") return "right";
    if (value == "中键点击") return "middle";
    if (value == "左键点击") return "left";
    throw std::runtime_error("鼠标按键类型无效");
}

std::pair<int, int> cell(const Json& value) {
    const auto fits_int = [](const Json& entry) {
        if (!entry.is_number_integer()) return false;
        const auto coordinate = entry.get<double>();
        return coordinate >= std::numeric_limits<int>::min() && coordinate <= std::numeric_limits<int>::max();
    };
    if (value.is_array() && value.size() >= 2 && fits_int(value[0]) && fits_int(value[1])) {
        return {value[0].get<int>(), value[1].get<int>()};
    }
    return {0, 0};
}

bool inside_window(const WindowInfo& game, std::pair<int, int> position) {
    const auto [x, y] = position;
    return x >= 0 && y >= 0 && x < game.width && y < game.height;
}

struct InventoryLayout {
    int columns;
    int rows;
    int first_x;
    int first_y;
    int cell_size;
};

InventoryLayout inventory_layout(const Json& config) {
    const auto read_setting = [&config](std::string_view name, int fallback) {
        if (!config.contains(name)) return fallback;
        const auto value = number(config, name, -1);
        if (value < 0 || std::trunc(value) != value || value > std::numeric_limits<int>::max()) return -1;
        return static_cast<int>(value);
    };
    const InventoryLayout layout{read_setting("width", 12), read_setting("height", 5),
        read_setting("first_slot_x", -1), read_setting("first_slot_y", -1), read_setting("cell_size", 30)};
    if (layout.columns < 1 || layout.rows < 1 || layout.columns > 100 || layout.rows > 100) {
        throw std::runtime_error("背包行列数无效，请检查任务的背包配置");
    }
    if (layout.first_x < 0 || layout.first_y < 0 || layout.first_x > 100000 || layout.first_y > 100000) {
        throw std::runtime_error("背包第一格坐标无效，请重新采集第一格");
    }
    if (layout.cell_size < 1 || layout.cell_size > 10000) throw std::runtime_error("背包格宽无效，请检查背包配置");
    return layout;
}

std::pair<int, int> starting_cell(const Json& task, const InventoryLayout& layout) {
    const auto& start = member(task, "start_position");
    if (!task.contains("start_position")) return {0, 0};
    if (!start.is_array() || start.size() < 2 || !start[0].is_number_integer() || !start[1].is_number_integer() ||
        start[0].get<double>() < 0 || start[0].get<double>() >= layout.rows ||
        start[1].get<double>() < 0 || start[1].get<double>() >= layout.columns) {
        throw std::runtime_error("起始格超出背包范围，请检查起始行和起始列");
    }
    return {start[0].get<int>(), start[1].get<int>()};
}

std::string canonical_key(std::string key) {
    std::ranges::transform(key, key.begin(), [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
    if (key == "control") return "ctrl";
    if (key == "escape") return "esc";
    if (key == "return") return "enter";
    return key;
}

}

void wait_for(std::stop_token stop, double seconds) {
    if (stop.stop_requested()) throw Cancelled{};
    if (seconds <= 0) return;
    std::condition_variable_any waiting;
    std::mutex mutex;
    std::unique_lock lock(mutex);
    waiting.wait_for(lock, stop, std::chrono::duration<double>(seconds), [] { return false; });
    if (stop.stop_requested()) throw Cancelled{};
}

InputSession::InputSession(Platform& platform, std::function<void(const std::string&)> log)
    : platform_(platform), log_(std::move(log)) {}

void InputSession::wait(std::stop_token stop, double seconds, bool require_focus) const {
    if (!require_focus && keys_.empty()) return wait_for(stop, seconds);
    // 持键时不能把失焦检测推迟到整段业务等待结束。
    constexpr auto focus_interval = std::chrono::milliseconds(10);
    using Clock = std::chrono::steady_clock;
    const auto start = Clock::now();
    for (;;) {
        if (stop.stop_requested()) throw Cancelled{};
        const auto game = platform_.game();
        if (!game.available() || !game.foreground) throw std::runtime_error("POE 窗口不可用或不在前台");
        if (platform_.failsafe()) throw std::runtime_error("鼠标进入主屏幕角落，任务已停止");
        const auto remaining = seconds - std::chrono::duration<double>(Clock::now() - start).count();
        if (remaining <= 0) return;
        wait_for(stop, std::min(remaining, std::chrono::duration<double>(focus_interval).count()));
    }
}

InputSession::~InputSession() {
    while (!keys_.empty()) {
        auto entry = keys_.extract(keys_.begin());
        try { platform_.release(entry.value()); }
        catch (const std::exception& error) {
            log_(error.what());
            try { platform_.release(entry.value()); }
            catch (const std::exception& retry) { log_(retry.what()); }
        }
    }
}

void InputSession::hold(const std::string& key) {
    auto [it, inserted] = keys_.insert(canonical_key(key));
    if (!inserted) return;
    try { platform_.hold(*it); }
    catch (...) { keys_.erase(it); throw; }
}

void InputSession::release(const std::string& key) {
    const auto found = keys_.find(canonical_key(key));
    if (found == keys_.end()) return;
    platform_.release(*found);
    keys_.erase(found);
}

bool InputSession::holds(const std::string& key) const {
    return keys_.contains(canonical_key(key));
}

void InputSession::with_keys(std::initializer_list<std::string> keys, const std::function<void()>& perform) {
    std::vector<std::string> added;
    auto release_added = [&] {
        for (auto it = added.rbegin(); it != added.rend(); ++it) {
            try { release(*it); } catch (const std::exception& error) { log_(error.what()); }
        }
    };
    try {
        for (const auto& key : keys) {
            if (keys_.contains(key)) continue;
            added.push_back(key);
            hold(key);
        }
        perform();
        for (auto it = added.rbegin(); it != added.rend(); ++it) release(*it);
    } catch (...) {
        release_added();
        throw;
    }
}

TaskExecution::TaskExecution(Platform& platform, std::mutex& clipboard_mutex, Json documents,
                             std::stop_token stop, Engine::Emit emit)
    : platform_(platform), clipboard_mutex_(clipboard_mutex), documents_(std::move(documents)), stop_(stop),
      emit_(std::move(emit)), level_(integer(member(documents_, "settings"), "log_level", 3)),
      input_(platform, [this](const auto& message) { log(message, 1); }) {}

void TaskExecution::log(const std::string& message, int level) const {
    if (level_ >= level) emit_("log.batch", {{"messages", Json::array({message})}});
}

WindowInfo TaskExecution::require_game(bool cursor_inside) const {
    wait_for(stop_, 0);
    if (platform_.failsafe()) throw std::runtime_error("鼠标进入主屏幕角落，任务已停止");
    const auto game = platform_.game();
    if (!game.available() || !game.foreground) throw std::runtime_error("POE 窗口不可用或不在前台");
    const auto [x, y] = platform_.cursor();
    if (cursor_inside && !game.contains(x, y)) throw std::runtime_error("鼠标已离开 POE 窗口");
    return game;
}

void TaskExecution::validate_window(const Json& task) const {
    const auto game = require_game(true);
    const auto resolution = text(task, "resolution");
    if (!resolution.empty() && resolution != "未知" && game.resolution() != resolution) {
        throw std::runtime_error("任务分辨率 " + resolution + " 与当前 " + game.resolution() + " 不匹配");
    }
}

Flow TaskExecution::run(std::string_view id, bool subtask) {
    const auto& task = member(member(member(documents_, "reforge"), "tasks"), id);
    if (task.is_null() || flag(task, "is_subtask") != subtask) throw std::runtime_error("找不到可运行的任务或子任务");
    const auto [position, inserted] = references_.insert(std::string(id));
    if (!inserted || references_.size() > 64) throw std::runtime_error("检测到任务循环引用或引用层级过深");
    struct Remove { std::set<std::string>& stack; std::set<std::string>::iterator iterator; ~Remove() { stack.erase(iterator); } } remove{references_, position};
    validate_window(task);
    Task current{task, std::nullopt};
    const Execution executor{
        [this](double seconds) { input_.wait(stop_, seconds); },
        [this, &current](const Step& step, bool in_loop) { return action(step, current, in_loop); },
        [this](ItemDetectionChecks checks) { return detect(checks); },
        [this](const auto& message) { log(message); },
    };
    if (task.contains("flow_graph")) {
        const auto graph = compile_graph(task.at("flow_graph"));
        const FlowActions actions{
            executor,
            [this] { require_game(false); },
            [this](const Json& params, const ReadReforgeItem& read_updated_item) { return match_affixes(params, read_updated_item); },
            [this, &current](const Step& step, const ContinuousItemCheck& check, bool clear_before_copy) {
                log("步骤 " + std::to_string(step.number) + " · 连用物品", 4);
                use_item(step.params, current, check, clear_before_copy);
            },
            [this] { return copy_text_for_detection(); },
        };
        return run_cycles(current, [&] { return execute_graph(graph, actions, current.round); });
    }
    const auto steps = compile_steps(member(task, "execution_steps"));
    if (steps.empty()) throw std::runtime_error("任务没有执行步骤");
    return run_cycles(current, [&] { return execute_steps(steps, executor); });
}

Flow TaskExecution::run_cycles(Task& task, const std::function<Flow()>& execute) {
    const int count = integer(task.value, "loop_count", 1);
    const double interval = number(task.value, "interval");
    if (count < 0 || interval < 0) throw std::runtime_error("任务次数或间隔无效");
    for (;;) {
        clear_task_clipboard(task);
        const auto flow = execute();
        if (flow == Flow::stop) return flow;
        if (count != 0 && task.round >= static_cast<std::uint64_t>(count)) return Flow::proceed;
        if (task.round < std::numeric_limits<std::uint64_t>::max()) ++task.round;
        input_.wait(stop_, interval > 0 ? interval : 0.001);
    }
}

Flow TaskExecution::action(const Step& step, Task& task, bool in_loop) {
    const auto& params = step.params;
    log("步骤 " + std::to_string(step.number) + " · " + step.type, 4);
    if (step.type == "delay") input_.wait(stop_, number(params, "delay_ms") / 1000.0);
    else if (step.type == "mouse_move") return mouse_move(params);
    else if (step.type == "use_item") use_item(params, task);
    else if (step.type == "click") click(params);
    else if (step.type == "clear_clipboard") clear_task_clipboard(task);
    else if (step.type == "keyboard") {
        require_game(false);
        const auto key = text(params, "key");
        const auto action = text(params, "action", "press");
        if (action == "keydown") input_.hold(key);
        else if (action == "keyup") input_.release(key);
        else if (action == "press") platform_.press(key, true);
        else throw std::runtime_error("键盘操作无效");
    } else if (step.type == "place_item") {
        require_game(true);
        const auto click_left = [this] { platform_.click("left"); };
        if (flag(params, "hold_shift")) input_.with_keys({"ctrl", "shift"}, click_left);
        else input_.with_keys({"ctrl"}, click_left);
    } else if (step.type == "reforge_item") return reforge(params, in_loop);
    else if (step.type == "reference_task") return run(text(params, "task_id"), true);
    else if (step.type == "move_to_inventory_start" || step.type == "move_inventory_cells") {
        move_inventory(step.type, params, task);
    } else throw std::runtime_error("该步骤无法运行：" + step.type);
    return Flow::proceed;
}

void TaskExecution::move_relative(int x, int y) {
    const auto game = require_game(false);
    if (!inside_window(game, {x, y})) throw std::runtime_error("POE 坐标超出窗口范围");
    platform_.move(game.x + x, game.y + y);
}

std::optional<std::pair<int, int>> TaskExecution::item_position(std::string_view name, const WindowInfo& game) const {
    const auto& entries = member(member(documents_, "coordinates"), game.resolution());
    const auto position = cell(member(entries, name));
    if (position == std::pair{0, 0}) return {};
    return position;
}

Flow TaskExecution::mouse_move(const Json& params) {
    if (text(params, "type") == "coordinate") {
        move_relative(integer(params, "x", -1), integer(params, "y", -1));
        return Flow::proceed;
    }
    const auto item = text(params, "item_name");
    const auto position = item_position(item, require_game(false));
    if (!position) {
        log("物品坐标未设置：" + item, 2);
        return Flow::proceed;
    }
    const auto [x, y] = *position;
    move_relative(x, y);
    if (flag(params, "check_quantity") && !find_quantity(item)) {
        log("所有位置均未检测到物品数量，停止任务", 1);
        return Flow::stop;
    }
    return Flow::proceed;
}

void TaskExecution::use_item(const Json& params, Task& task, const ContinuousItemCheck& check,
    bool clear_before_copy) {
    if (check && input_.holds("shift")) throw std::runtime_error("进入连用模式前请先释放流程中按住的 Shift");
    const auto game = require_game(true);
    const auto item = text(params, "item_name");
    const auto source = item_position(item, game);
    if (!source || !inside_window(game, *source)) {
        throw std::runtime_error("使用物品的坐标未设置或超出 POE 窗口：" + item);
    }
    const auto destination = inventory_destination(task, false, {0, 0});
    if (!inside_window(game, destination.position)) {
        throw std::runtime_error("使用物品的背包目标格超出 POE 窗口");
    }
    const auto interval = number(params, "interval_ms") / 1000.0;
    const auto to_screen = [&game](std::pair<int, int> position) {
        return std::pair{game.x + position.first, game.y + position.second};
    };
    const auto check_window = [this, &game] {
        const auto current = require_game(true);
        if (current.handle != game.handle || current.x != game.x || current.y != game.y ||
            current.width != game.width || current.height != game.height) {
            throw std::runtime_error("使用物品期间 POE 窗口发生变化");
        }
    };
    const auto check_position = [this, &check_window](std::pair<int, int> position) {
        check_window();
        if (platform_.cursor() != position) throw std::runtime_error("鼠标已离开使用物品的点击位置");
    };
    const auto click_at = [this, &check_position](std::pair<int, int> position, std::string_view button) {
        check_position(position);
        platform_.click(button);
    };

    const auto source_screen = to_screen(*source);
    const auto target_screen = to_screen(destination.position);
    const auto perform = [&] {
        check_window();
        platform_.move(source_screen.first, source_screen.second);
        input_.wait(stop_, interval);
        click_at(source_screen, "right");
        input_.wait(stop_, interval);
        check_window();
        platform_.move(target_screen.first, target_screen.second);
        task.inventory_cell = destination.cell;
        input_.wait(stop_, interval);
        if (check) apply_continuously(interval, check, [&] { check_position(target_screen); }, clear_before_copy);
        else click_at(target_screen, "left");
    };
    if (check) {
        check_window();
        input_.with_keys({"shift"}, perform);
    } else {
        perform();
    }
}

void TaskExecution::apply_continuously(double interval, const ContinuousItemCheck& check,
    const std::function<void()>& verify_target, bool clear_before_copy) {
    auto previous = copy_confirmed_item(clear_before_copy, verify_target).clipboard;
    const ReadReforgeItem read_updated_item = [&](const Json& conditions) {
        auto result = copy_confirmed_item(clear_before_copy, verify_target, previous, &conditions);
        previous = std::move(result.clipboard);
        return std::move(result.item);
    };
    for (;;) {
        verify_target();
        platform_.click("left");
        if (check(read_updated_item)) return;
        input_.wait(stop_, interval);
    }
}

bool TaskExecution::find_quantity(const std::string& item) {
    if (parse_item(copy_item()).quantity) return true;
    const auto resolution = require_game(true).resolution();
    auto& entries = documents_["coordinates"][resolution];
    std::map<unsigned long, std::pair<int, int>> candidates;
    for (const auto& [name, position] : entries.items()) {
        if (!name.starts_with(item + "-") || !position.is_array()) continue;
        auto suffix = name.substr(item.size() + 1);
        if (!suffix.empty() && suffix.size() <= 9 && std::ranges::all_of(suffix, [](unsigned char ch) { return std::isdigit(ch); })) {
            candidates.emplace(std::stoul(suffix), cell(position));
        }
    }
    for (const auto& [_, position] : candidates) {
        if (position == std::pair{0, 0}) continue;
        move_relative(position.first, position.second);
        if (!parse_item(copy_item()).quantity) continue;
        entries[item] = {position.first, position.second};
        emit_("coordinate.updated", {{"name", item}, {"resolution", resolution}, {"position", entries[item]}});
        return true;
    }
    return false;
}

void TaskExecution::click(const Json& params) {
    require_game(true);
    const auto button = click_button(params);
    if (button != "left" || !flag(params, "check_item_picked")) {
        platform_.click(button);
        return;
    }
    for (int attempt = 0; attempt < 5; ++attempt) {
        std::lock_guard lock(clipboard_mutex_);
        require_game(true);
        platform_.clear_clipboard();
        platform_.click("left");
        input_.wait(stop_, 0.03);
        input_.with_keys({"ctrl"}, [this] { platform_.press("c", true); });
        input_.wait(stop_, 0.05);
        if (has_text(platform_.read_clipboard())) return;
    }
    log("物品拾取检查未读到内容", 2);
}

static void clear_clipboard_with_retry(Platform& platform, std::stop_token stop, const std::function<void()>& check_target) {
    const auto deadline = std::chrono::steady_clock::now() + clipboard_open_timeout;
    for (;;) {
        check_target();
        try {
            platform.clear_clipboard();
            return;
        } catch (const ClipboardBusy&) {
            if (std::chrono::steady_clock::now() >= deadline) throw;
        }
        wait_for(stop, clipboard_poll_seconds);
    }
}

std::string copy_game_item(Platform& platform, InputSession& input, std::stop_token stop,
    const std::function<void()>& check_target, std::chrono::milliseconds timeout, bool clear_before_copy) {
    if (clear_before_copy) clear_clipboard_with_retry(platform, stop, check_target);
    else check_target();
    std::optional<std::uint32_t> previous_sequence;
    input.with_keys({"ctrl"}, [&] {
        if (!clear_before_copy) previous_sequence = platform.clipboard_sequence();
        platform.press("c", true);
    });
    const auto deadline = std::chrono::steady_clock::now() + timeout;
    for (;;) {
        check_target();
        try {
            auto clipboard = platform.read_clipboard(previous_sequence);
            if (has_text(clipboard) || std::chrono::steady_clock::now() >= deadline) return clipboard;
        } catch (const ClipboardBusy&) {
            if (std::chrono::steady_clock::now() >= deadline) throw;
        }
        wait_for(stop, clipboard_poll_seconds);
    }
}

void TaskExecution::clear_task_clipboard(const Task& task) {
    std::lock_guard lock(clipboard_mutex_);
    clear_clipboard_with_retry(platform_, stop_, [&] { validate_window(task.value); });
}

std::string TaskExecution::copy_item(double before, const std::function<void()>& verify_target,
    std::chrono::milliseconds response_timeout, bool clear_before_copy) {
    std::lock_guard lock(clipboard_mutex_);
    require_game(true);
    input_.wait(stop_, before);
    return copy_game_item(platform_, input_, stop_, [&] {
        if (verify_target) verify_target();
        else require_game(true);
    }, response_timeout, clear_before_copy);
}

TaskExecution::ItemSnapshot TaskExecution::copy_confirmed_item(bool clear_before_copy,
    const std::function<void()>& verify_target, std::string_view previous, const Json* fast_miss_conditions) {
    std::string candidate;
    bool recognized = false;
    bool changed = false;
    bool confirmation_required = fast_miss_conditions == nullptr;
    const auto deadline = std::chrono::steady_clock::now() + item_confirmation_timeout;
    double before = verify_target ? 0 : 0.05;
    do {
        auto value = copy_item(before, verify_target, item_copy_timeout, clear_before_copy);
        before = item_copy_retry_gap_seconds;
        auto item = parse_item(value);
        if (!item.recognized) {
            candidate.clear();
            continue;
        }
        recognized = true;
        if (value == previous) {
            candidate.clear();
            continue;
        }
        changed = true;
        if (value == candidate || (!confirmation_required && !matches_reforge(item, *fast_miss_conditions))) {
            return {std::move(value), std::move(item)};
        }
        // Once a possible hit appears, wait for concordant text even if the next sample misses.
        confirmation_required = true;
        candidate = std::move(value);
    } while (std::chrono::steady_clock::now() < deadline);
    if (!recognized) {
        if (!verify_target) return {};
        throw std::runtime_error(previous.empty() ? "首次连用前未读取到可识别的物品信息" : "连用点击后未读取到可识别的物品信息");
    }
    if (!changed) throw std::runtime_error("连用点击后仍读到洗练前的物品信息，等待刷新超时");
    throw std::runtime_error("连续复制未读到一致的物品信息，无法确认洗练结果");
}

std::string TaskExecution::copy_item_with_retries(bool clear_before_copy) {
    for (int attempt = 0; attempt < detection_copy_attempts; ++attempt) {
        const double before = attempt == 0 ? 0 : item_copy_retry_gap_seconds;
        auto value = copy_item(before, {}, item_copy_timeout, clear_before_copy);
        if (has_text(value)) return value;
    }
    return {};
}

std::string TaskExecution::copy_text_for_detection() {
    try {
        return copy_item_with_retries(false);
    } catch (const std::exception& error) {
        require_game(true);
        log(std::string("文本检测失败：") + error.what(), 2);
        return {};
    }
}

ItemDetection TaskExecution::detect(ItemDetectionChecks checks) {
    require_game(true);
    try {
        return parse_item_detection(copy_item_with_retries(checks.clear_clipboard_before_copy), checks);
    } catch (const std::exception& error) {
        // 窗口失效时让上层停止；剪贴板读取失败只跳过检测块。
        require_game(true);
        log(std::string("物品检测失败：") + error.what(), 2);
        return {};
    }
}

bool TaskExecution::match_affixes(const Json& params, const ReadReforgeItem& read_updated_item) {
    const bool clear_before_copy = flag(params, "clear_clipboard_before_copy", true);
    const auto item = read_updated_item ? read_updated_item(params) : copy_confirmed_item(clear_before_copy, {}).item;
    const auto matched = matches_reforge(item, params);
    std::string message = matched ? "物品符合洗练条件" : "物品未匹配洗练条件";
    if (matched && level_ >= 3) {
        const auto bonuses = map_bonus_summary(item);
        if (!bonuses.empty()) message += "（" + bonuses + "）";
    }
    log(message);
    return matched;
}

Flow TaskExecution::reforge(const Json& params, bool in_loop) {
    if (!match_affixes(params) || !flag(params, "stop_on_match", true)) return Flow::proceed;
    return in_loop ? Flow::break_loop : Flow::stop;
}

TaskExecution::InventoryDestination TaskExecution::inventory_destination(
    const Task& task, bool reset, std::pair<int, int> offset) const {
    const auto& saved = member(task.value, "inventory_config");
    const auto layout = inventory_layout(saved.is_object() ? saved : member(documents_, "inventory"));
    auto [row, column] = reset || !task.inventory_cell ? starting_cell(task.value, layout) : *task.inventory_cell;
    if (!reset) {
        const auto horizontal = static_cast<long long>(column) + offset.first;
        const auto index = horizontal * layout.rows + row + offset.second;
        if (index < 0 || index >= layout.columns * layout.rows) {
            throw std::runtime_error("移动单元格的目标超出背包范围");
        }
        row = static_cast<int>(index % layout.rows);
        column = static_cast<int>(index / layout.rows);
    }
    return {{layout.first_x + column * layout.cell_size, layout.first_y + row * layout.cell_size}, {row, column}};
}

void TaskExecution::move_inventory(std::string_view type, const Json& params, Task& task) {
    const bool reset = type == "move_to_inventory_start";
    const auto offset = reset ? std::pair{0, 0} : std::pair{integer(params, "dx_cells"), integer(params, "dy_cells", 1)};
    const auto destination = inventory_destination(task, reset, offset);
    require_game(true);
    move_relative(destination.position.first, destination.position.second);
    task.inventory_cell = destination.cell;
}

}
