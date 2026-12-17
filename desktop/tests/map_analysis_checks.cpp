#include "host/hotkeys.hpp"
#include "host/trade_lookup.hpp"
#include "map_analysis.hpp"

namespace {

using namespace poe;
using namespace std::chrono_literals;

constexpr std::string_view map_header = "物品类别: 地图\r\n稀有度：稀有\r\n异界之眼\r\n地图（16 阶）\r\n--------\r\n";
constexpr std::string_view example_affix = "{ 前缀属性 \"终极的\" (等阶：1) }\r\n玩家会受到血痕锯刃魔的袭击\r\n";
constexpr std::string_view ordinary_affix = "{ 后缀属性 \"终极的仿品\" }\r\n怪物有额外火焰抗性\r\n";

void expect(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

template<class Action>
void expect_error(Action action, std::string_view message) {
    try { action(); }
    catch (const std::runtime_error& error) {
        expect(std::string_view(error.what()).find(message) != std::string_view::npos, error.what());
        return;
    }
    throw std::runtime_error("expected map analysis to reject the request");
}

void catalog_checks() {
    const auto start = std::string(map_header) + "物品稀有度: +201%\r\n--------\r\n";
    const auto single = analyze_map_item(start + std::string(example_affix));
    const Json single_bonus{{"rarity", 8}, {"currency", 47}, {"threads", nullptr}, {"maps", nullptr}};
    expect(single.at("rows") == Json::array({{{"name", "终极的"}, {"prefix", true}, {"bonuses", single_bonus}}}),
        "map analysis did not match the example name or preserve missing bonuses");

    const auto result = analyze_map_item(start + std::string(example_affix) + std::string(ordinary_affix) +
        "{ 后缀属性 \"转瞬之\" }\r\n玩家身上的增益效果消减速度加快 70%\r\n"
        "{ 后缀属性 \"暴击之\" }\r\n怪物在击中时获得暴击球\r\n"
        "{ 前缀属性 \"坚信的\" }\r\n");
    expect(result.at("totals") == Json{{"rarity", 30}, {"currency", 94}, {"threads", 35}, {"maps", 35}},
        "map totals included properties, missed matching names or did not sum bonuses");
    const auto& rows = result.at("rows");
    expect(rows.size() == 4 && rows[1].at("name") == "转瞬之" && rows[2].at("name") == "暴击之",
        "map affixes were partially matched or reordered");
    expect(rows[0].at("prefix") == true && rows[1].at("prefix") == false &&
        rows[2].at("prefix") == false && rows[3].at("prefix") == true, "map affix kinds did not follow the copied headers");

    const auto empty = analyze_map_item(start + std::string(ordinary_affix));
    expect(empty.at("rows").empty() &&
        empty.at("totals") == Json{{"rarity", nullptr}, {"currency", nullptr}, {"threads", nullptr}, {"maps", nullptr}},
        "an unmatched rare map did not retain four missing bonuses");
}

void eligibility_checks() {
    for (const auto* rarity : {"普通", "魔法", "传奇"}) {
        expect(analyze_map_item(std::string("物品类别: 地图\n稀有度: ") + rarity + "\n--------\n" +
            std::string(example_affix)).is_null(), "map analysis accepted an unsupported rarity");
    }
    for (const auto* marker : {"已腐化", "二次腐化"}) {
        expect(analyze_map_item(std::string(map_header) + std::string(example_affix) + marker).is_null(),
            "map analysis accepted a corrupted map");
    }
    expect(analyze_map_item("物品类别: 地图碎片\n稀有度: 稀有\n--------\n" + std::string(example_affix)).is_null(),
        "map analysis treated a fragment as a map");
}

void shortcut_checks() {
    const Json settings = Json::object();
    Hotkeys::validate_changes(settings, {{"map_analysis_hotkey", "alt+f"}});
    Hotkeys::validate_changes(settings, {{"map_analysis_hotkey", ""}});
    expect_error([&] { Hotkeys::validate_changes(settings, {{"trade_hotkey", "CTRL+F"}}); }, "地图词缀分析");
    expect_error([&] { Hotkeys::validate_changes(settings, {{"map_analysis_hotkey", "alt+d"}}); }, "查价");
    expect_error([&] { Hotkeys::validate_changes(settings, {{"map_analysis_hotkey", "ctrl"}}); }, "普通按键");
}

Json finish_capture(TradeLookup& lookup) {
    const auto deadline = std::chrono::steady_clock::now() + 2s;
    do {
        const auto updates = lookup.take_updates();
        if (!lookup.busy()) return updates.empty() ? Json() : updates.back().state;
        std::this_thread::sleep_for(1ms);
    } while (std::chrono::steady_clock::now() < deadline);
    throw std::runtime_error("map capture timed out");
}

void capture_checks() {
    TradeLookup lookup([](auto, auto, auto, auto, auto) -> TradeHttpResponse {
        throw std::runtime_error("unexpected trade request");
    });
    const auto copy_map = [](auto) { return std::string(map_header) + std::string(example_affix); };
    const auto copy_ring = [](auto) { return "物品类别: 戒指\n稀有度: 普通\n齿轮戒指\n--------\n"; };
    lookup.capture(copy_ring);
    const auto trade = finish_capture(lookup);
    expect(trade.at("status") == "ready", "trade capture did not prepare a draft");
    lookup.capture(copy_map, ItemLookupMode::map_analysis);
    lookup.capture(copy_ring);
    expect(finish_capture(lookup).at("status") == "mapAnalysis", "map capture called the trade site or overlapped another copy");
    expect_error([&] { lookup.prepare_search("standard", {{"draftId", trade.at("id")}}); }, "已失效");

    lookup.capture([](std::stop_token stop) {
        while (!stop.stop_requested()) std::this_thread::sleep_for(1ms);
        return std::string(map_header);
    }, ItemLookupMode::map_analysis);
    lookup.cancel();
    expect(finish_capture(lookup).is_null(), "cancelled map capture produced stale data");

    lookup.capture([](auto) -> std::string { throw std::runtime_error("copy failed"); }, ItemLookupMode::map_analysis);
    expect(finish_capture(lookup).at("status") == "mapAnalysisError", "map capture failure lost its mode");
    lookup.capture(copy_ring);
    expect(finish_capture(lookup).at("status") == "ready", "trade capture did not resume after map analysis");
}

}

void check_map_analysis() {
    catalog_checks();
    eligibility_checks();
    shortcut_checks();
    capture_checks();
}
