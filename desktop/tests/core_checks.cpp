#include "host/shortcut_queue.hpp"
#include "runtime_events.hpp"
#include "host/transfer_budget.hpp"
#include "host/trade_wait.hpp"
#include "host/panel_access.hpp"
#include <atomic>
#include "config.hpp"
#include "engine.hpp"
#include "items.hpp"
#include "task_execution.hpp"

#include <chrono>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <thread>

namespace {

using namespace poe;
namespace fs = std::filesystem;

void expect(bool condition, std::string_view label) {
    if (!condition) throw std::runtime_error(std::string(label));
}

void expect_rejected(const auto& operation, std::string_view reason) {
    try { operation(); }
    catch (const std::runtime_error& error) {
        expect(std::string_view(error.what()).find(reason) != std::string_view::npos, error.what());
        return;
    }
    throw std::runtime_error("operation should have been rejected: " + std::string(reason));
}

Json step(std::string type, Json params = Json::object()) {
    return {{"type", std::move(type)}, {"params", std::move(params)}, {"enabled", true}};
}

Json round_end_graph(Json branch = step("move_to_inventory_start", {{"round", 1}})) {
    const auto node = [](std::string_view id, Json action) {
        return Json{{"id", id}, {"x", 0}, {"y", 0}, {"step", std::move(action)}};
    };
    const auto edge = [](std::string_view from, std::string_view port, std::string_view to) {
        return Json{{"from", from}, {"port", port}, {"to", to}};
    };
    return {{"version", 2}, {"nodes", Json::array({
        node("start", step("start")), node("branch", std::move(branch)),
        node("first", step("keyboard", {{"key", "a"}})), node("later", step("keyboard", {{"key", "b"}})),
        node("end-first", step("end")), node("end-later", step("end")),
    })}, {"edges", Json::array({
        edge("start", "next", "branch"), edge("branch", "hit", "first"), edge("branch", "miss", "later"),
        edge("first", "next", "end-first"), edge("later", "next", "end-later"),
    })}};
}

Json branched() {
    return Json::array({
        step("loop_start", {{"loop_count", 3}}),
        step("item_detection", {{"item_detection_block_version", 1}, {"rarity_check_enabled", true}}),
        step("delay", {{"label", "common"}}),
        step("item_detection_branch_start", {{"rarities", Json::array({"normal", "magic"})}}),
        step("click", {{"label", "basic"}}), step("item_detection_branch_end"),
        step("item_detection_branch_start", {{"rarities", Json::array({"rare"})}}),
        step("keyboard", {{"label", "rare"}}), step("item_detection_branch_end"),
        step("item_detection_end"),
        step("delay", {{"label", "after"}}), step("loop_end"),
    });
}

void sequence_checks() {
    const auto sequence = branched();
    auto compiled = compile_steps(sequence);
    const std::vector<std::string> input{"magic", "rare", "unique"};
    std::size_t index = 0;
    std::vector<std::string> visited;
    Execution actions{
        [](double) {},
        [&](const Step& value, bool in_loop) {
            expect(in_loop, "loop context missing");
            visited.push_back(text(value.params, "label"));
            return Flow::proceed;
        },
        [&](ItemDetectionChecks checks) {
            expect(checks.rarity, "rarity was not requested");
            return ItemDetection{true, input.at(index++)};
        },
        [](const auto&) {},
    };
    expect(execute_steps(compiled, actions) == Flow::proceed, "workflow outcome");
    expect(visited == std::vector<std::string>{"common", "basic", "after", "common", "rare", "after", "after"}, "branch isolation");
    auto without_rarity = sequence;
    without_rarity[1]["params"]["rarity_check_enabled"] = false;
    visited.clear();
    actions.detect = [](ItemDetectionChecks checks) {
        expect(!checks.rarity, "disabled detection read rarity");
        return ItemDetection{true, std::nullopt};
    };
    execute_steps(compile_steps(without_rarity), actions);
    expect(visited == std::vector<std::string>{"common", "after", "common", "after", "common", "after"}, "disabled rarity");
    const auto old = compile_steps(Json::array({step("item_detection"), step("delay")}));
    expect(old.size() == 2 && old.front().children.empty(), "legacy item detection absorbed following steps");
}

void parser_checks() {
    expect(item_rarity("物品类别: 地图\r\n稀 有 度：魔法\r\n--------\r\n") == "magic", "Chinese rarity");
    expect(item_rarity("Item Class: Maps\nRarity: Unique\n--------\n") == "unique", "English rarity");
    expect(item_rarity("物品类别: 地图\n稀有度: 普通\n") == "normal", "normal rarity");
    expect(!item_rarity("Item Class: Maps\n--------\nItem Rarity: Rare"), "property interpreted as rarity");
    const auto item = parse_item(
        "物品类别: 地图\n稀 有 度: 稀有\n地图\n--------\n"
        "更多丝线：+30%\n更多圣甲虫: +50%\n--------\n{ 前缀属性 \"危险\" }\n怪物造成的伤害提高 30%");
    expect(item.map && item.rarity == "rare" && item.affixes.size() == 1, "map parsing");
    Json criterion = {{"include_affixes", {{"and_affixes", Json::array({"More Threads >= 30", "危险 > 25"})}}}, {"total_affix_count", 1}};
    expect(matches_reforge(item, criterion), "combined map and affix criteria");
    criterion["exclude_affixes"] = {"更多圣甲虫 >= 50"};
    expect(!matches_reforge(item, criterion), "excluded map property");
    expect(parse_item("Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: 1,002 / 2,000").quantity == 1002, "currency stack");
}

void text_match_checks() {
    constexpr auto clipboard = "稀有度：稀有\r\n已腐化\r\n已腐化\r\nMap [T16]";
    expect(matches_clipboard_text(clipboard, "\t稀有度：稀有 \r\n \t\r\n腐化\n不存在", 2), "literal text threshold");
    expect(!matches_clipboard_text(clipboard, "已腐化\n\n不存在", 2), "one line counted multiple occurrences");
    expect(matches_clipboard_text(clipboard, "已腐化\n已腐化", 2), "repeated rules should count separately");
    expect(matches_clipboard_text(clipboard, "[T16]", 1), "punctuation should match literally");
    expect(!matches_clipboard_text(clipboard, "map", 1), "text match should respect case");
    expect(!matches_clipboard_text(clipboard, " \t\n\r\n", 1), "blank rules should not match");
    expect(!matches_clipboard_text("", "已腐化", 1), "empty clipboard should not match");

    for (const auto& count : Json::array({0, -1, 1.5, "2", 2147483648LL, nullptr})) {
        const auto graph = round_end_graph(step("text_detection", {{"min_matches", count}}));
        expect_rejected([&] { compile_graph(graph); }, "最少命中条数");
    }
    const auto graph = round_end_graph(step("text_detection", {{"match_text", Json::array()}}));
    expect_rejected([&] { compile_graph(graph); }, "匹配文本格式");
}

void resolution_persistence_checks(ConfigStore& config) {
    const auto old_coordinates = config.documents().at("coordinates");
    const auto old_tasks = config.documents().at("reforge");
    expect(old_coordinates.at("48x33").at("旧坐标") == Json::array({10, 20}), "legacy coordinate lost");
    expect(text(old_tasks.at("tasks").at("1"), "resolution") == "48x33", "legacy task resolution lost");
    auto coordinates = old_coordinates;
    coordinates["default"] = {{"物品", {10, 20}}};
    coordinates["800x600"] = {{"物品", {20, 30}}};
    auto tasks = old_tasks;
    tasks["tasks"]["2"] = {{"name", "新任务"}, {"resolution", "800x600"}, {"execution_steps", Json::array()}};
    config.save("coordinates", coordinates);
    config.save("reforge", tasks);
    const auto saved = config.documents();
    expect(saved.at("coordinates") == coordinates, "coordinate save did not preserve legacy and supported groups");
    expect(saved.at("reforge").at("tasks").at("1") == old_tasks.at("tasks").at("1"), "legacy task changed during save");
    expect(text(saved.at("reforge").at("tasks").at("2"), "resolution") == "800x600", "minimum task resolution rejected");
    for (const auto* size : {"799x900", "1920x599", "800x", "800x600\n"}) {
        auto invalid_coordinates = coordinates;
        invalid_coordinates[size] = coordinates.at("800x600");
        expect_rejected([&] { config.save("coordinates", invalid_coordinates); }, "800×600");
        tasks["tasks"]["2"]["resolution"] = size;
        expect_rejected([&] { config.save("reforge", tasks); }, "800×600");
    }
    coordinates["48x33"]["新增坐标"] = {10, 20};
    expect_rejected([&] { config.save("coordinates", coordinates); }, "800×600");
    expect(config.documents() == saved, "rejected save changed configuration");
    tasks["tasks"]["1"]["resolution"] = "";
    tasks["tasks"]["2"]["resolution"] = "未知";
    config.save("reforge", tasks);
}

void settings_persistence_checks(ConfigStore& imported, const fs::path& scratch) {
    auto expected = imported.documents().at("settings");
    expect(expected.at("game_resource_directory") == "", "old settings should default to no game directory");
    constexpr auto resource_directory = "E:\\测试\\流放之路(511)";
    imported.update_settings({{"game_resource_directory", resource_directory}});
    imported.update_settings({{"task_panel_transparency", 30}});
    imported.update_settings({{"task_panel_x", -100}, {"task_panel_y", 120}});
    const auto updated = imported.update_settings({{"left_hotkey", "f8"}, {"log_level", 2}});
    expected.update({{"task_panel_transparency", 30}, {"task_panel_x", -100}, {"task_panel_y", 120},
        {"left_hotkey", "f8"}, {"log_level", 2}, {"game_resource_directory", resource_directory}});
    expect(updated == expected, "settings update lost another field or returned stale values");
    expect_rejected([&] { imported.update_settings(Json::array()); }, "应用设置改动须为 JSON 对象");
    expect(imported.documents().at("settings") == expected, "invalid settings update changed the document");

    const auto directory = scratch / "blocked-settings";
    ConfigStore blocked(directory);
    const auto before = blocked.documents().at("settings");
    const auto destination = directory / fs::path(u8"应用设置.json");
    fs::create_directories(destination);
    expect_rejected([&] { blocked.update_settings({{"log_level", 1}}); }, "无法替换配置文件");
    expect(fs::is_directory(destination) && blocked.documents().at("settings") == before,
        "failed settings write changed the destination or published a new value");
    fs::remove(destination);
    const auto retried = blocked.update_settings({{"log_level", 1}});
    expect(integer(retried, "log_level") == 1 && ConfigStore(directory).documents().at("settings") == retried,
        "settings update did not persist after retrying");
}

void trade_settings_checks(const fs::path& scratch) {
    const auto dir = scratch / "trade-legacy";
    fs::create_directory(dir);
    write_text_file(dir / fs::path(u8"应用设置.json"), R"({"未知设置":"保留"})");
    ConfigStore settings(dir);
    expect(text(settings.documents().at("settings"), "trade_league") == "standard" &&
        text(settings.documents().at("settings"), "trade_hotkey") == "alt+d", "legacy trade defaults missing");
    expect(text(settings.documents().at("settings"), "map_analysis_hotkey") == "ctrl+f", "legacy map shortcut default missing");
    settings.update_settings({{"trade_league", "season"}, {"trade_hotkey", "ctrl+d"}});
    const ConfigStore reloaded(dir);
    expect(text(reloaded.documents().at("settings"), "trade_league") == "season" &&
        text(reloaded.documents().at("settings"), "trade_hotkey") == "ctrl+d" &&
        text(reloaded.documents().at("settings"), "未知设置") == "保留", "trade settings did not persist");
    expect_rejected([&] { settings.update_settings({{"trade_league", "invalid"}}); }, "查价区服无效");
    settings.update_settings({{"trade_hotkey", ""}, {"map_analysis_hotkey", "ctrl+shift+f"}});
    expect(text(ConfigStore(dir).documents().at("settings"), "trade_hotkey", "alt+d").empty(), "clearing trade shortcut did not persist");
    expect(text(ConfigStore(dir).documents().at("settings"), "map_analysis_hotkey") == "ctrl+shift+f", "map shortcut did not persist");
    settings.update_settings({{"map_analysis_hotkey", ""}});
    expect(text(ConfigStore(dir).documents().at("settings"), "map_analysis_hotkey", "ctrl+f").empty(), "map shortcut was not cleared");
}

void size_limit_checks(const fs::path& scratch) {
    const auto path = scratch / "limits";
    ConfigStore config(path);
    const auto file = scratch / "incoming.json";
    const Json task = {{"name", "大任务"}, {"execution_steps", Json::array()},
                       {"description", std::string(16 * 1024 * 1024, 'a')}};
    write_text_file(file, task.dump());
    config.import_task(file);
    expect_rejected([&] { config.import_task(file); }, "超过 32 MiB");
    expect(config.documents().at("reforge").at("tasks").size() == 1 &&
        ConfigStore(path).documents() == config.documents(), "oversize import damaged the stored document");
}

void change_checks(const fs::path& scratch) {
    const auto path = scratch / "concurrent";
    ConfigStore config(path);
    Json patch = {{"document", "timing"}, {"op", "put"}, {"version", 0}, {"id", "1"},
        {"value", {{"id", 1}, {"interval", 50}, {"key", "f3"}}}};
    config.save("timing", config.changed_document(patch));
    expect_rejected([&] { config.changed_document(patch); }, "配置已更新");
    patch["id"] = "2";
    patch["value"]["id"] = 2;
    config.save("timing", config.changed_document(patch));
    expect(ConfigStore(path).documents().at("timing").at("tasks").size() == 2, "independent updates lost");
    patch["op"] = "clear";
    expect_rejected([&] { config.changed_document(patch); }, "配置已更新");
    patch["version"] = 2;
    config.save("timing", config.changed_document(patch));
    expect(config.documents().at("timing").at("tasks").empty(), "clear failed");
    Json point = {{"document","coordinates"}, {"op","put"}, {"id","重铸石"}, {"version",0},
        {"resolution","800x600"}, {"value",Json::array({3,4})}};
    config.save("coordinates", config.changed_document(point));
    expect_rejected([&] { config.changed_document(point); }, "配置已更新");
    point["resolution"] = "1280x720";
    config.save("coordinates", config.changed_document(point));
    point["op"] = "remove";
    point["version"] = 2;
    config.save("coordinates", config.changed_document(point));
    const auto coordinates = ConfigStore(path).documents().at("coordinates");
    expect(coordinates.at("800x600").contains("重铸石") && coordinates.at("1280x720").empty(), "coordinate merge");
    write_text_file(scratch / "blocked", "occupied");
    ConfigStore blocked(scratch / "blocked");
    try { blocked.save("inventory", Json::object()); throw Cancelled{}; }
    catch (const fs::filesystem_error&) {}
    expect(blocked.versions().at("inventory") == 0, "failed write advanced version");
}

void panel_checks() {
    Json item = {{"id","3"}, {"kind","reforge"}};
    expect(panel::allowed("task.stop", item) && panel::allowed("shell.editTask", item), "missing panel action");
    for (const auto method : {"config.mutate","config.get","task.import","trade.auth.clear","shell.exit","resources.open"})
        expect(!panel::allowed(method, item), "excess panel access");
    item["kind"] = "timing";
    expect(!panel::allowed("task.stop", item), "panel stopped individual timer");
    const auto tasks = panel::tasks({{"3", {{"name","test"}, {"flow_graph", "private"}}},
        {"4", {{"is_subtask",true}}}});
    expect(tasks.size() == 1 && tasks.front().size() == 2, "panel received task internals");
    expect(panel::event({{"event","log.batch"}, {"data",item}}).is_null(), "panel received logs");
    expect(!panel::window({{"x",1}}).contains("x"), "panel received mouse position");
}

void event_checks() {
    TransferBudget budget;
    const auto first = budget.reserve(TransferBudget::capacity / 2);
    const auto second = budget.reserve(TransferBudget::capacity / 2);
    expect_rejected([&] { budget.reserve(1); }, "传输已达到上限");
    budget.release(first);
    budget.release(first);
    budget.release(second);
    expect(!budget.active() && budget.peak() == TransferBudget::capacity, "transfer accounting");
    RuntimeEvents events;
    for (const auto resolution : {"800x600", "1280x720"}) {
        for (int i = 0; i < 2; ++i) events.push("coordinate.updated",
            {{"name", "点金石"}, {"resolution", resolution}, {"position", Json::array({i, i})}});
    }
    events.push("task.state", Json::object());
    for (int i = 0; i < 10000; ++i) events.push("log.batch", {{"messages", Json::array({"日志"})}});
    events.push("coordinate.updated", {{"name","删除项"}, {"resolution","800x600"}, {"position", Json::array({1,2})}});
    events.discard_coordinate({"800x600", "删除项"});
    const auto batch = events.take();
    expect(batch.latest.contains("task.state") && batch.messages.size() == 512 && batch.dropped == 9488 &&
        batch.coordinates.size() == 2 && batch.coordinates.at({"800x600", "点金石"})[0] == 1, "event isolation");
}

void persistence_checks() {
    const auto scratch = fs::temp_directory_path() / ("poe-core-checks-" +
        std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directory(scratch);
    struct Cleanup { fs::path path; ~Cleanup() { std::error_code error; fs::remove_all(path, error); } } cleanup{scratch};
    trade_settings_checks(scratch);
    size_limit_checks(scratch);
    change_checks(scratch);
    panel_checks();
    event_checks();
    ConfigStore source(scratch / "unused");
    auto settings = source.documents().at("settings");
    settings.erase("game_resource_directory");
    settings["未知设置"] = Json::array({1, 2});
    settings["collect_hotkey"] = "f4";
    settings["coord_hotkey"] = "f5";
    fs::create_directory(scratch / "new");
    write_text_file(scratch / "new" / fs::path(u8"应用设置.json"), settings.dump(2));
    write_text_file(scratch / "new" / fs::path(u8"物品坐标.json"), R"({"48x33":{"旧坐标":[10,20]}})");
    write_text_file(scratch / "new" / fs::path(u8"洗练任务.json"),
        R"({"tasks":{"1":{"name":"旧任务","resolution":"48x33","execution_steps":[]}}})");
    ConfigStore target(scratch / "new");
    expect(!target.load_main_window_size(), "missing window size had no default fallback");
    const MainWindowSize window_size{1080, 740, true};
    target.save_main_window_size(window_size);
    expect(target.documents().at("settings").at("未知设置") == Json::array({1, 2}), "unknown field lost");
    expect(text(target.documents().at("settings"), "collect_hotkey") == "f4" &&
        text(target.documents().at("settings"), "coord_hotkey") == "f5", "legacy coordinate hotkeys lost");
    settings_persistence_checks(target, scratch);
    resolution_persistence_checks(target);
    auto tasks = target.documents().at("reforge");
    tasks["tasks"]["3"] = {{"name", "多个结束本轮"}, {"flow_graph", round_end_graph()}};
    const auto text_graph = round_end_graph(step("text_detection", {{"match_text", "稀有度：稀有\n\n已腐化"}, {"min_matches", 2}}));
    tasks["tasks"]["4"] = {{"name", "检测物品文本"}, {"flow_graph", text_graph}};
    target.save("reforge", tasks);
    ConfigStore reloaded(scratch / "new");
    expect(reloaded.documents() == target.documents(), "migration does not round trip");
    expect(reloaded.documents().at("reforge").at("tasks").at("4").at("flow_graph") == text_graph,
        "text detection graph did not survive save and reload");
    expect(reloaded.load_main_window_size() == window_size && !source.load_main_window_size(),
        "window size was not restored or affected another config directory");
    expect(ConfigStore(scratch / "new" / "").load_main_window_size() == window_size,
        "trailing separator changed the window size path");
    expect_rejected([&] { reloaded.save_main_window_size({0, 600, false}); }, "窗口宽高须为正整数");
    const auto exported = scratch / "task.json";
    target.export_task("3", exported);
    const auto imported = target.import_task(exported);
    expect(imported != "3" && ConfigStore(scratch / "new").documents() == target.documents(), "task import failed");
}

class FakePlatform final : public Platform {
public:
    WindowInfo game() const override { return target; }
    std::pair<int, int> cursor() const override { return pointer; }
    bool failsafe() const override { return false; }
    void move(int, int) override {}
    void click(std::string_view button) override { if (on_click) on_click(button); }
    void press(std::string_view key, bool game_only) override {
        pressed.emplace_back(key);
        if (on_press) on_press(key, game_only);
    }
    bool press_if(std::string_view key, const std::function<bool()>& ready) override {
        if (!ready()) return false;
        press(key, true);
        return true;
    }
    void hold(std::string_view key) override { held.emplace_back(key); }
    void release(std::string_view key) override {
        if (reject_release) {
            reject_release = false;
            throw std::runtime_error("模拟首次释放失败");
        }
        released.emplace_back(key);
    }
    void clear_clipboard() override { ++clears; clipboard_text.clear(); }
    std::uint32_t clipboard_sequence() const override { return clipboard_version; }
    std::string read_clipboard(std::optional<std::uint32_t> version) override {
        if (on_read) on_read();
        return version == clipboard_version ? std::string{} : clipboard_text;
    }
    WindowInfo target{1, true, 0, 0, 800, 600};
    std::pair<int, int> pointer{10, 10};
    std::function<void(std::string_view)> on_click;
    std::function<void(std::string_view, bool)> on_press;
    std::function<void()> on_read;
    std::string clipboard_text;
    std::uint32_t clipboard_version = 0;
    int clears = 0;
    bool reject_release = false;
    std::vector<std::string> held, released, pressed;
};

void flask_input_checks() {
    auto platform = std::make_unique<FakePlatform>();
    auto& input = *platform;
    Engine engine([](const auto&, const auto&) {}, std::move(platform));
    const auto target = engine.game_window();
    const auto now = std::chrono::steady_clock::now();
    const auto expires = now + std::chrono::seconds(3);
    expect_rejected([&] { engine.press_flask("F1", target, {}, expires); }, "药剂按键");
    std::stop_source stop;
    stop.request_stop();
    expect(!engine.press_flask("2", target, stop.get_token(), expires), "stopped flask pressed");
    expect(!engine.press_flask("2", target, {}, now), "expired flask pressed");
    input.target.foreground = false;
    expect(!engine.press_flask("2", target, {}, expires), "background flask pressed");
    input.target = target;
    ++input.target.x;
    expect(!engine.press_flask("2", target, {}, expires), "moved window accepted");
    input.target = target;
    ++input.target.handle;
    expect(!engine.press_flask("2", target, {}, expires), "other window accepted");
    input.target = target;
    expect(engine.press_flask("5", target, {}, expires), "foreground flask refused");
    expect(input.pressed == std::vector<std::string>{"5"} && input.held.empty(), "unexpected flask input");
}

void trade_capture_checks() {
    auto platform = std::make_unique<FakePlatform>();
    auto& input = *platform;
    const auto verify_copy = [&](std::string_view key, bool game_only) {
        expect(key == "c" && game_only && input.held.back() == "ctrl", "trade copy did not send game-only Ctrl+C");
    };
    Engine engine([](const auto&, const auto&) {}, std::move(platform));
    const auto target = engine.trade_target();
    expect(target.has_value(), "foreground game was not eligible");
    input.clipboard_text = "old clipboard item";
    input.on_press = verify_copy;
    expect(engine.copy_trade_item(*target, {}).empty() && input.clears == 0, "trade copy accepted stale clipboard or cleared it");
    ++input.pointer.first;
    input.on_press = [&](auto key, auto game_only) {
        verify_copy(key, game_only);
        ++input.pointer.second;
    };
    int reads = 0;
    input.on_read = [&] {
        input.pointer = {-30, 100};
        if (++reads == 1) throw ClipboardBusy{};
        if (reads == 2) return;
        ++input.clipboard_version;
        input.clipboard_text = "new clipboard item";
    };
    const auto snapshot = engine.copy_trade_item(*target, {});
    input.clipboard_text = "different item";
    expect(snapshot == "new clipboard item" && reads == 3 && input.pressed.size() == 2,
        "cursor motion invalidated the copy or triggered a second Ctrl+C");
    expect(!engine.trade_target(), "trade started outside the game");
    input.pointer = target->cursor;
    input.on_read = {};
    input.on_press = [&](auto, auto) { input.target.foreground = false; };
    expect_rejected([&] { engine.copy_trade_item(*target, {}); }, "游戏窗口已变化");
    expect(input.held == input.released && !engine.trade_target(), "focus loss retained keys or allowed capture");
    input.target.foreground = true;
    input.on_press = {};
    const Json documents{{"timing", {{"tasks", {{"busy", {{"key", "a"}, {"interval", 1000}}}}}}}};
    engine.start("timing", "busy", documents, true);
    expect_rejected([&] { engine.copy_trade_item(*target, {}); }, "请先停止正在运行的任务和连点");
    engine.stop_all();
}

void trade_copy_cleanup_checks() {
    auto platform = std::make_unique<FakePlatform>();
    auto& input = *platform;
    Engine engine([](const auto&, const auto&) {}, std::move(platform));
    const auto target = engine.trade_target().value();
    for (auto field : {&WindowInfo::x, &WindowInfo::y, &WindowInfo::width, &WindowInfo::height}) {
        ++(input.target.*field);
        expect_rejected([&] { engine.copy_trade_item(target, {}); }, "游戏窗口已变化");
        input.target = target.window;
    }
    ++input.target.handle;
    expect_rejected([&] { engine.copy_trade_item(target, {}); }, "游戏窗口已变化");
    expect(input.held.empty() && input.pressed.empty(), "copy sent input to a different window");
    input.target = target.window;
    input.on_press = [](auto, auto) { throw std::runtime_error("copy failed"); };
    expect_rejected([&] { engine.copy_trade_item(target, {}); }, "copy failed");
    std::stop_source stop;
    input.on_press = [&](auto, auto) { stop.request_stop(); };
    try {
        engine.copy_trade_item(target, stop.get_token());
        throw std::runtime_error("trade copy ignored emergency stop");
    } catch (const Cancelled&) {}
    expect(input.held.size() == 2 && input.held == input.released, "failed or cancelled copy retained Ctrl");
}

void place_item_checks() {
    for (const auto& params : {Json::object(), Json{{"hold_shift", false}}, Json{{"hold_shift", true}}}) {
        const bool shift = flag(params, "hold_shift");
        const std::vector<std::string> expected_keys = shift ? std::vector<std::string>{"ctrl", "shift"}
            : std::vector<std::string>{"ctrl"};
        const auto expected_releases = std::vector<std::string>(expected_keys.rbegin(), expected_keys.rend());
        const Json task = {{"execution_steps", Json::array({step("place_item", params)})}};
        const Json documents = {{"reforge", {{"tasks", {{"task", task}}}}}};
        for (bool fail : {false, true}) {
            FakePlatform platform;
            int clicks = 0;
            platform.on_click = [&](auto button) {
                expect(button == "left", "place item used the wrong mouse button");
                expect(platform.held == expected_keys && platform.released.empty(), "wrong modifiers at left click");
                ++clicks;
                if (fail) throw std::runtime_error("simulated left click failure");
            };
            std::mutex clipboard;
            TaskExecution execution(platform, clipboard, documents, {}, [](const auto&, const auto&) {});
            if (fail) expect_rejected([&] { execution.run("task"); }, "simulated left click failure");
            else expect(execution.run("task") == Flow::proceed, "place item stopped the task");
            expect(clicks == 1 && platform.released == expected_releases, "place item did not clean up its modifiers");
        }
    }
}

void round_end_checks() {
    auto graph = round_end_graph();
    auto single = graph;
    single["nodes"].erase(single["nodes"].size() - 1);
    single["edges"].back()["to"] = "end-first";
    for (const auto& flow_graph : {graph, single}) {
        const Json task = {{"flow_graph", flow_graph}, {"loop_count", 3},
            {"inventory_config", {{"first_slot_x", 10}, {"first_slot_y", 10}}}};
        const Json documents = {{"reforge", {{"tasks", {{"task", task}}}}}};
        FakePlatform platform;
        std::mutex clipboard;
        TaskExecution execution(platform, clipboard, documents, {}, [](const auto&, const auto&) {});
        expect(execution.run("task") == Flow::proceed, "round-end graph stopped the task early");
        expect(platform.pressed == std::vector<std::string>{"a", "b", "b"}, "round-end nodes counted the wrong number of rounds");
    }
}

void text_detection_execution_checks() {
    struct Scenario { bool enabled; int copy_succeeds_on; int min_matches; bool hit; int copies; };
    const Scenario scenarios[] = {{true, 1, 0, true, 1}, {true, 2, 2, true, 2}, {true, 1, 3, false, 1},
        {true, 0, 2, false, 3}, {false, 1, 2, false, 0}};
    for (const auto [enabled, copy_succeeds_on, min_matches, hit, copies] : scenarios) {
        Json params = {{"match_text", "稀有度：稀有\n腐化"}};
        if (min_matches > 0) params["min_matches"] = min_matches;
        auto branch = step("text_detection", std::move(params));
        branch["enabled"] = enabled;
        auto graph = round_end_graph(std::move(branch));
        graph["nodes"].push_back({{"id", "prepare"}, {"x", 0}, {"y", 0}, {"step", step("keyboard", {{"key", "x"}})}});
        graph["edges"][0]["to"] = "prepare";
        graph["edges"].push_back({{"from", "prepare"}, {"port", "next"}, {"to", "branch"}});
        const Json documents = {{"reforge", {{"tasks", {{"task", {{"flow_graph", graph}}}}}}}};
        FakePlatform platform;
        int attempts = 0;
        platform.on_press = [&](auto key, bool game_only) {
            if (key == "c") expect(game_only && !platform.held.empty() && platform.held.back() == "ctrl",
                "copy did not target the game with Ctrl");
            if (key == "x" || (key == "c" && ++attempts == copy_succeeds_on)) {
                ++platform.clipboard_version;
                platform.clipboard_text = key == "c" && min_matches == 0 ? "稀有度：稀有" : "稀有度：稀有\r\n已腐化";
            }
        };
        std::mutex clipboard;
        TaskExecution execution(platform, clipboard, documents, {}, [](const auto&, const auto&) {});
        expect(execution.run("task") == Flow::proceed, "text detection stopped the task");
        expect(!platform.pressed.empty() && platform.pressed.back() == (hit ? "a" : "b"), "text detection took the wrong branch");
        expect(attempts == copies && platform.clears == 1 && platform.held == platform.released,
            "text detection did not reuse the copy retries or clean up Ctrl");
    }
}

void text_detection_failure_checks() {
    const auto graph = round_end_graph(step("text_detection", {{"match_text", "已腐化"}}));
    const Json documents = {{"reforge", {{"tasks", {{"task", {{"flow_graph", graph}}}}}}}};
    FakePlatform platform;
    std::mutex clipboard;
    std::stop_source stop;
    std::vector<std::string> logs;
    TaskExecution execution(platform, clipboard, documents, stop.get_token(), [&](const std::string& event, const Json& body) {
        if (event == "log.batch") logs.push_back(body.at("messages").at(0).get<std::string>());
    });
    platform.on_read = [] { throw std::runtime_error("模拟剪贴板读取失败"); };
    expect(execution.run("task") == Flow::proceed && platform.pressed == std::vector<std::string>{"c", "b"} &&
        logs == std::vector<std::string>{"文本检测失败：模拟剪贴板读取失败"}, "copy failure should log and take the miss branch");
    platform.on_press = [&](auto, bool) { platform.target.foreground = false; };
    expect_rejected([&] { execution.run("task"); }, "POE 窗口不可用或不在前台");
    platform.target.foreground = true;
    platform.on_press = [&](auto, bool) { stop.request_stop(); };
    try {
        execution.run("task");
        throw std::runtime_error("text detection ignored cancellation");
    } catch (const Cancelled&) {}
    expect(platform.pressed == std::vector<std::string>{"c", "b", "c", "c"} && platform.held == platform.released,
        "cancelled or failed text copy did not release Ctrl or executed a branch");
}

void coordinate_capture_checks() {
    auto platform = std::make_unique<FakePlatform>();
    auto* window = platform.get();
    Engine engine([](const auto&, const auto&) {}, std::move(platform));
    window->target = {1, true, -1600, 120, 1600, 900};
    const auto target = engine.prepare_coordinate_capture("1600x900");
    const Json expected = {{"x", 100}, {"y", 45}, {"resolution", "1600x900"}};
    expect(engine.capture_coordinate(target, {-1500, 165}) == expected, "negative screen coordinate did not convert");
    window->target.foreground = false;
    expect(engine.capture_coordinate(target, {-1500, 165}) == expected, "background game coordinate capture failed");
    expect_rejected([&] { engine.capture_coordinate(target, {-1605, 105}); }, "游戏画面内");
    expect_rejected([&] { engine.capture_coordinate(target, {0, 120}); }, "游戏画面内");
    expect_rejected([&] { engine.prepare_coordinate_capture("800x600"); }, "请切换到 800x600");

    window->target = {1, true, 0, 0, 800, 600};
    expect_rejected([&] { engine.capture_coordinate(target, {0, 0}); }, "分辨率已变化");
    const auto minimum = engine.prepare_coordinate_capture("800x600");
    expect(engine.capture_coordinate(minimum, {799, 599}).at("resolution") == "800x600", "minimum game resolution rejected");
    window->target.handle = 2;
    expect_rejected([&] { engine.capture_coordinate(minimum, {0, 0}); }, "窗口已变化");
    for (const auto& target : {WindowInfo{1, true, 0, 0, 799, 900}, WindowInfo{1, true, 0, 0, 1920, 599}, WindowInfo{}}) {
        window->target = target;
        const auto status = engine.window_status();
        expect(!flag(status, "available") && text(status, "resolution") == "未知", "unusable resolution reported as detected");
        expect_rejected([&] { engine.prepare_coordinate_capture({}); }, "800×600");
    }
}

void coordinate_session_checks() {
    auto platform = std::make_unique<FakePlatform>();
    Engine engine([](const auto&, const auto&) {}, std::move(platform));
    std::vector<std::string> writes;
    bool overlay = false, visible = true, fail_to_show = false;
    CoordinateCapture capture(
        [&](auto expected) { return engine.prepare_coordinate_capture(expected); },
        [&](const auto& window, auto point, auto name) {
            auto result = engine.capture_coordinate(window, point);
            if (!name.empty()) writes.emplace_back(name);
            return result;
        },
        [&](auto) {
            overlay = true;
            visible = false;
            if (fail_to_show) throw std::runtime_error("覆盖层创建失败");
        },
        [&](bool restore) { overlay = false; visible = restore; });
    const CoordinateCaptureRequest item{"item", {}, "混沌石"};
    capture.start(item);
    expect(!visible && overlay && capture.matches("item") && !capture.matches("other"), "capture session did not start");
    expect_rejected([&] { capture.start(item); }, "已有坐标");
    expect(capture.finish().at("status") == "cancelled" && writes.empty(), "cancelled capture wrote coordinates");
    expect(visible && !overlay && !capture.active() && capture.finish().is_null(), "cancel did not restore exactly once");

    capture.start(item);
    expect(capture.finish(ScreenPoint{800, 599}).at("status") == "error" && writes.empty(), "invalid click wrote coordinates");
    expect(visible && !overlay, "invalid click did not restore the UI");
    capture.start({"draft", "800x600", {}});
    const auto draft = capture.finish(ScreenPoint{30, 40});
    expect(draft == Json{{"session", "draft"}, {"status", "captured"}, {"x", 30}, {"y", 40}, {"resolution", "800x600"}} &&
        writes.empty(), "draft capture did not return both fields without saving");
    capture.start(item);
    expect(capture.finish(ScreenPoint{30, 40}).at("status") == "captured" && writes == std::vector<std::string>{"混沌石"},
        "selected item was not saved once after confirmation");
    expect(visible && !overlay, "confirmation did not restore the UI");

    fail_to_show = true;
    expect_rejected([&] { capture.start(item); }, "覆盖层创建失败");
    expect(visible && !overlay && !capture.active(), "start failure left the UI hidden or captured");
    fail_to_show = false;
    capture.start(item);
    capture.discard();
    expect(!visible && !overlay && !capture.active() && writes.size() == 1, "shutdown did not release capture without saving");
}

void coordinate_task_guard_checks() {
    Engine engine([](const auto&, const auto&) {}, std::make_unique<FakePlatform>());
    engine.start("left", {}, Json::object());
    expect_rejected([&] { engine.prepare_coordinate_capture({}); }, "请先停止所有任务和连点");
    engine.stop_all();
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(1);
    while (!engine.state().at("running").empty() && std::chrono::steady_clock::now() < deadline) {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    expect(engine.prepare_coordinate_capture({}).available(), "capture remained unavailable after input cleanup");
}

void reference_checks() {
    Json parent = {{"execution_steps", Json::array({
        step("keyboard", {{"key", "a"}}), step("reference_task", {{"task_id", "child"}}),
        step("keyboard", {{"key", "c"}}),
    })}};
    Json child = {{"is_subtask", true}, {"execution_steps", Json::array({
        step("keyboard", {{"key", "b"}}),
    })}};
    Json documents = {{"reforge", {{"tasks", {{"parent", parent}, {"child", child}}}}}};
    FakePlatform platform;
    std::mutex clipboard;
    const std::stop_source stop;
    TaskExecution execution(platform, clipboard, documents, stop.get_token(), [](const auto&, const auto&) {});
    expect(execution.run("parent") == Flow::proceed, "reference execution failed");
    expect(platform.pressed == std::vector<std::string>{"a", "b", "c"}, "reference execution order");
}

void deadline_checks() {
    using namespace std::chrono_literals;
    std::stop_source stop;
    TradeWait pending(TradeWait::Clock::now() + 5s, stop.get_token());
    unsigned bytes = 0;
    pending.complete(1, 123);
    expect(pending.wait(1, bytes) && bytes == 123, "synchronous callback lost");
    std::jthread cancel([&] { std::this_thread::sleep_for(5ms); stop.request_stop(); });
    const auto before = TradeWait::Clock::now();
    expect(!pending.wait(2, bytes) && TradeWait::Clock::now() - before < 1s, "request cancellation stalled");
    TradeWait expired(TradeWait::Clock::now(), {});
    expired.complete(1, 2);
    expect(!expired.wait(1, bytes), "accepted late response");
}

void automation_checks() {
    using namespace std::chrono_literals;
    const Json docs = {{"settings", {{"left_click_interval", 500}}},
        {"timing", {{"tasks", {{"1", {{"key", "f1"}, {"interval", 5000}}},
            {"2", {{"key", "f2"}, {"interval", 5000}, {"active", false}}}}}}}};
    auto platform = std::make_unique<FakePlatform>();
    auto& fake = *platform;
    std::atomic_int presses = 0;
    fake.on_press = [&](auto, auto) { ++presses; };
    Engine engine([](auto, auto) {}, std::move(platform));
    auto wait = [](auto ready) {
        const auto limit = std::chrono::steady_clock::now() + 2s;
        while (!ready() && std::chrono::steady_clock::now() < limit) std::this_thread::sleep_for(1ms);
        expect(ready(), "virtual task did not settle");
    };
    ShortcutQueue keys;
    keys.push({{"action", "timing"}});
    const auto ticket = keys.take().front().interrupt;
    engine.start_timing(docs, ticket);
    engine.start_timing(docs, ticket);
    wait([&] { return presses > 0; });
    keys.push({{"action", "stop"}});
    wait([&] { return engine.state().at("running").empty(); });
    engine.shutdown();
    expect(presses == 1, "duplicate or disabled timer started");
    for (std::size_t mode = 0; mode < 3; ++mode) {
        std::atomic_bool clicked = false;
        fake.target.foreground = true;
        fake.on_click = [&](auto) {
            if (mode == 0) fake.target.foreground = false;
            clicked = true;
            if (mode == 1) throw std::runtime_error("模拟点击异常");
        };
        engine.start("left", {}, docs);
        wait([&] { return clicked.load(); });
        if (mode != 2) wait([&] { return engine.state().at("running").empty(); });
        engine.shutdown();
        expect(fake.held.size() == mode + 1 && fake.held == fake.released, "clicker retained input");
    }
}

void shortcut_checks() {
    ShortcutQueue queue;
    queue.push({{"action", "left"}, {"phase", "down"}});
    queue.push({{"action", "timing"}});
    const auto stale = queue.take();
    queue.push({{"action", "left"}, {"phase", "up"}});
    expect(stale.front().interrupt.stop_requested() && !stale.back().interrupt.stop_requested(), "key-up isolation");
    queue.push({{"action", "reforge"}});
    queue.push({{"action", "stop"}});
    expect(stale.back().interrupt.stop_requested(), "emergency waited for dispatch");
    const auto events = queue.take();
    expect(events.size() == 1 && text(events.front().event, "action") == "stop", "queued start survived emergency");
    queue.push({{"action", "right"}});
    expect(!queue.take().front().interrupt.stop_requested(), "emergency blocked future starts");
}

void flask_shortcut_checks() {
    ShortcutQueue queue;
    queue.push({{"action", ocr::toggle_action}});
    queue.push({{"action", "timing"}});
    const auto active = queue.take();
    queue.push({{"action", "reforge"}});
    queue.push({{"action", ocr::toggle_action}});
    queue.push({{"action", ShortcutQueue::escape_action}});
    queue.push({{"action", ShortcutQueue::escape_action}});
    const auto pending = queue.take();
    expect(!active.front().interrupt.stop_requested() && active.back().interrupt.stop_requested(),
           "Esc did not isolate the running flask monitor");
    expect(pending.size() == 2 && text(pending.front().event, "action") == ocr::toggle_action &&
           !pending.front().interrupt.stop_requested(), "Esc dropped pending flask toggle");
    expect(text(pending.back().event, "action") == "stop" && pending.back().scope == StopScope::except_flasks,
           "Esc requested a full stop");
    queue.cancel();
    expect(active.front().interrupt.stop_requested() && pending.front().interrupt.stop_requested(),
           "Stop All did not cancel flasks");
    queue.push({{"action", ocr::toggle_action}});
    const auto restarted = queue.take();
    queue.push({{"action", "stop"}});
    queue.push({{"action", ShortcutQueue::escape_action}});
    const auto stopped = queue.take();
    expect(restarted.front().interrupt.stop_requested() && stopped.front().scope == StopScope::all,
           "Esc weakened a queued emergency stop");
}

void cleanup_checks() {
    FakePlatform platform;
    {
        InputSession input(platform, [](const auto&) {});
        input.hold("shift");
        try {
            input.with_keys({"ctrl", "alt"}, [] { throw Cancelled{}; });
        } catch (const Cancelled&) {
            expect(platform.released == std::vector<std::string>{"alt", "ctrl"}, "clipboard keys not released");
        }
    }
    expect(platform.released == std::vector<std::string>{"alt", "ctrl", "shift"}, "held key not released on shutdown");
    {
        InputSession retry(platform, [](const auto&) {});
        retry.hold("ctrl");
        platform.reject_release = true;
    }
    expect(platform.released.size() == 4 && platform.released.back() == "ctrl", "failed release not retried");
    std::stop_source stop;
    stop.request_stop();
    try {
        wait_for(stop.get_token(), 1);
    } catch (const Cancelled&) {
        return;
    }
    throw std::runtime_error("cancellation ignored");
}

}

int main() {
    try {
        sequence_checks();
        parser_checks();
        text_match_checks();
        persistence_checks();
        flask_input_checks();
        trade_capture_checks();
        trade_copy_cleanup_checks();
        place_item_checks();
        round_end_checks();
        text_detection_execution_checks();
        text_detection_failure_checks();
        coordinate_capture_checks();
        coordinate_session_checks();
        coordinate_task_guard_checks();
        reference_checks();
        automation_checks();
        deadline_checks();
        shortcut_checks();
        flask_shortcut_checks();
        cleanup_checks();
        std::cout << "C++ workflow, parsing, configuration and cleanup checks passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
