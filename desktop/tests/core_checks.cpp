#include "config.hpp"
#include "engine.hpp"
#include "items.hpp"
#include "task_execution.hpp"

#include <chrono>
#include <filesystem>
#include <iostream>
#include <stdexcept>

namespace {

using namespace poe;
namespace fs = std::filesystem;

void expect(bool condition, std::string_view label) {
    if (!condition) throw std::runtime_error(std::string(label));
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

void persistence_checks() {
    const auto scratch = fs::temp_directory_path() / ("poe-core-checks-" +
        std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directory(scratch);
    struct Cleanup { fs::path path; ~Cleanup() { std::error_code error; fs::remove_all(path, error); } } cleanup{scratch};
    ConfigStore source(scratch / "old");
    auto settings = source.documents().at("settings");
    settings["未知设置"] = Json::array({1, 2});
    source.save("settings", settings);
    ConfigStore target(scratch / "new");
    target.import_legacy(scratch / "old");
    expect(target.documents().at("settings").at("未知设置") == Json::array({1, 2}), "unknown field lost");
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
    WindowInfo target{1, true, 0, 0, 100, 100};
    std::pair<int, int> pointer{10, 10};
    std::vector<std::string> held, released, pressed;
};

void coordinate_capture_checks() {
    auto platform = std::make_unique<FakePlatform>();
    auto* window = platform.get();
    Engine engine([](const auto&, const auto&) {}, std::move(platform));
    window->target = {1, true, -1600, 120, 1600, 900};
    window->pointer = {-1500, 165};
    const Json expected = {{"x", 100}, {"y", 45}, {"resolution", "1600x900"}};
    expect(engine.capture_coordinate() == expected, "foreground coordinate capture failed");
    window->target.foreground = false;
    expect(engine.capture_coordinate() == expected, "background game coordinate capture failed");
    window->pointer = {-1605, 105};
    expect(engine.capture_coordinate() == Json{{"x", -5}, {"y", -15}, {"resolution", "1600x900"}},
        "coordinate capture outside the game client area failed");

    window->target = {};
    try { engine.capture_coordinate(); }
    catch (const std::runtime_error&) { return; }
    throw std::runtime_error("coordinate capture accepted an unavailable game window");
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
        reference_checks();
        cleanup_checks();
        std::cout << "C++ workflow, parsing, configuration and cleanup checks passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
