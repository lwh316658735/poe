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

void persistence_checks() {
    const auto scratch = fs::temp_directory_path() / ("poe-core-checks-" +
        std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directory(scratch);
    struct Cleanup { fs::path path; ~Cleanup() { std::error_code error; fs::remove_all(path, error); } } cleanup{scratch};
    ConfigStore source(scratch / "old");
    auto settings = source.documents().at("settings");
    settings["未知设置"] = Json::array({1, 2});
    settings["collect_hotkey"] = "f4";
    settings["coord_hotkey"] = "f5";
    source.save("settings", settings);
    write_text_file(scratch / "old" / fs::path(u8"物品坐标.json"), R"({"48x33":{"旧坐标":[10,20]}})");
    write_text_file(scratch / "old" / fs::path(u8"洗练任务.json"),
        R"({"tasks":{"1":{"name":"旧任务","resolution":"48x33","execution_steps":[]}}})");
    ConfigStore target(scratch / "new");
    target.import_legacy(scratch / "old");
    expect(target.documents().at("settings").at("未知设置") == Json::array({1, 2}), "unknown field lost");
    expect(text(target.documents().at("settings"), "collect_hotkey") == "f4" &&
        text(target.documents().at("settings"), "coord_hotkey") == "f5", "legacy coordinate hotkeys lost");
    resolution_persistence_checks(target);
    ConfigStore reloaded(scratch / "new");
    expect(reloaded.documents() == target.documents(), "migration does not round trip");
    try {
        target.import_legacy(scratch / "old");
    } catch (const std::runtime_error&) {
        return;
    }
    throw std::runtime_error("existing destination was overwritten");
}

class FakePlatform final : public Platform {
public:
    WindowInfo game() const override { return target; }
    std::pair<int, int> cursor() const override { return pointer; }
    bool failsafe() const override { return false; }
    void move(int, int) override {}
    void click(std::string_view) override {}
    void press(std::string_view key, bool) override { pressed.emplace_back(key); }
    void hold(std::string_view key) override { held.emplace_back(key); }
    void release(std::string_view key) override { released.emplace_back(key); }
    void clear_clipboard() override {}
    std::uint32_t clipboard_sequence() const override { return 0; }
    std::string read_clipboard(std::optional<std::uint32_t>) override { return {}; }
    WindowInfo target{1, true, 0, 0, 800, 600};
    std::pair<int, int> pointer{10, 10};
    std::vector<std::string> held, released, pressed;
};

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
        persistence_checks();
        coordinate_capture_checks();
        coordinate_session_checks();
        coordinate_task_guard_checks();
        reference_checks();
        cleanup_checks();
        std::cout << "C++ workflow, parsing, configuration and cleanup checks passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
