#include "host/trade_market.hpp"

namespace {

using namespace poe;

void expect(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

void modifier_source_tags(TradeStatCatalog& catalog) {
    auto draft = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n红玉戒指\n--------\n"
        "+25% 火焰抗性 (crafted)\n{ 分裂的后缀属性 }\n+30% 火焰抗性\n"
        "{ 后缀属性 }\n+38% 火焰抗性");
    catalog.resolve(draft, {});
    const auto& mods = draft.modifiers;
    expect(mods.size() == 3 && mods[0].effects.front().stat_ids == std::vector<std::string>{"crafted.stat_3372524247"} &&
        mods[1].effects.front().stat_ids == std::vector<std::string>{"fractured.stat_3372524247"} &&
        mods[2].effects.front().stat_ids == std::vector<std::string>{"explicit.stat_3372524247"},
        "modifier was bound to the wrong source category");
    expect(trade_draft_state(draft, "1").at("modifiers")[1].at("section") == "suffix",
        "modifier sections lost the suffix title");

    auto basic = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n红玉戒指\n--------\n"
        "+15% 火焰抗性\n允许的前缀 -2");
    catalog.resolve(basic, {});
    const auto basic_state = trade_draft_state(basic, "2");
    const auto& rows = basic_state.at("modifiers");
    expect(rows.size() == 2 && basic.modifiers[0].effects.front().stat_ids.size() == 3 &&
        rows[0].at("fractured") == false && rows[0].at("section") == "affix" &&
        rows[1].at("section") == "base", "unlabelled basic modifiers were discarded or assigned an affix kind");
}

Json query_for(const TradeDraft& draft, Json stats, std::string_view rarity = "rare", Json statuses = Json::array()) {
    Json query;
    TradeMarket market([&](auto, auto body, auto, auto, auto) {
        query = Json::parse(body).at("query");
        return TradeHttpResponse{200, R"({"id":"test","result":[],"total":0})", {}};
    });
    const Json params{{"rarity", rarity}, {"stats", std::move(stats)}, {"statusFilters", std::move(statuses)}};
    market.search(prepare_trade_search(draft, "standard", params), "verified_session", {});
    return query;
}

constexpr auto gold_ring_text = R"ring(物品类别: 戒指
稀 有 度: 稀有
不祥 宝戒
金光戒指
--------
需求:
等级: 67
--------
物品等级: 84
--------
{ 基底属性 — 掉落 }
物品稀有度 +15(6-15)%
--------
{ 破碎的 前缀属性 "普兰德斯的" (等阶：1) — 掉落 }
物品稀有度 +65(25-28)%
{ 前缀属性 "沸腾的" (等阶：5) — 防御, 能量护盾 }
-58(23-26) 最大能量护盾
{ 后缀属性 "挖掘之" (等阶：1) — 掉落 }
物品稀有度 +61(21-26)%
{ 后缀属性 "极乐之" (等阶：3) — 魔力 }
魔力再生速度提高 103(40-49)%
{ 大师级 后缀属性 "工艺之" (等级：1) — 速度, 召唤生物 }
召唤生物的移动速度减慢 35(-13--17)%
--------
已复制
--------
分裂之物
--------
出售获得通货:非绑定)ring";

void reflected_gold_ring(TradeStatCatalog& catalog) {
    auto draft = read_trade_item(gold_ring_text);
    catalog.resolve(draft, {});
    const auto state = trade_draft_state(draft, "1");
    const auto& rows = state.at("modifiers");
    expect(state.at("item") == "金光戒指" && state.at("rarity") == "rare" &&
        state.at("statusFilters")[0].at("selected") == true && state.at("statusFilters")[3].at("selected") == false,
        "mirrored and fractured item markers were conflated with split");
    expect(rows.size() == 6 && rows[1].at("fractured") == true && rows[1].at("defaultMin") == 65 &&
        rows[2].at("defaultMin") == -58 && rows[3].at("defaultMin") == 61 && rows[4].at("defaultMin") == 103 &&
        rows[5].at("defaultMin") == -35, "reflected modifiers lost their source or signed values");
    const auto craft = query_for(draft, Json::array({{{"rowId", 5}, {"min", -35}}}));
    expect(craft["stats"][0]["filters"] == Json::array({{{"id", "crafted.stat_174664100"}, {"value", {{"min", -35}}}}}),
        "reduced minion speed did not match the signed crafted stat");
    auto stats = Json::array({{{"rowId", 1}, {"min", 65}, {"fractured", true}},
        {{"rowId", 3}, {"min", 61}, {"fractured", false}}});
    const auto original = query_for(draft, stats, "rare", {"mirrored"});
    expect(original.at("type") == "金光戒指" && original["filters"]["misc_filters"]["filters"]["mirrored"]["option"] == "true" &&
        original["stats"][0]["filters"] == Json::array({
            {{"id", "fractured.stat_3917489142"}, {"value", {{"min", 65}}}},
            {{"id", "explicit.stat_3917489142"}, {"value", {{"min", 61}}}}}),
        "gold ring lost the separate fractured and explicit rarity conditions");
    stats[0]["fractured"] = false;
    const auto ordinary = query_for(draft, stats, "rare", {"mirrored"});
    expect(ordinary["stats"][0]["filters"] == Json::array({{{"id", "explicit.stat_3917489142"}, {"value", {{"min", 65}}}}}),
        "same-source rarity thresholds did not share the stricter lower bound");
}

void fracture_selection(TradeStatCatalog& catalog) {
    auto draft = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n集成戒指\n--------\n"
        "{ 基底属性 }\n+15% 火焰抗性\n--------\n"
        "{ 破碎的 前缀属性 \"普兰德斯的\" (等阶：1) — 掉落 }\n物品稀有度 +20(16-20)%\n"
        "{ 后缀属性 \"火山之\" }\n+38(36-41)% 火焰抗性\n--------\n破碎物品");
    catalog.resolve(draft, {});
    const auto rows = trade_draft_state(draft, "1").at("modifiers");
    expect(rows.size() == 3 && !rows[0].contains("fractured") && rows[1].at("section") == "prefix" &&
        rows[1].at("fractured") == true && rows[1].at("canToggleFracture") == true && rows[1].at("defaultMin") == 20 &&
        rows[2].at("fractured") == false && rows[2].at("canToggleFracture") == true, "incorrect fracture defaults");
    Json selection = Json::array({{{"rowId", 1}, {"min", 17}, {"max", 20}}, {{"rowId", 2}, {"min", 38}}});
    const auto initial = query_for(draft, selection);
    expect(initial["stats"][0]["filters"][0].at("id") == "fractured.stat_3917489142" &&
        initial["stats"][0]["filters"][1].at("id") == "explicit.stat_3372524247" &&
        initial["filters"]["misc_filters"]["filters"]["split"]["option"] == "false" &&
        !initial["filters"]["misc_filters"]["filters"].contains("fractured_item"), "fracture changed the entire item");
    selection[0]["fractured"] = false;
    selection[1]["fractured"] = true;
    const auto changed = query_for(draft, selection);
    expect(changed["stats"].size() == 1 && changed["stats"][0]["filters"] == Json::array({
        {{"id", "explicit.stat_3917489142"}, {"value", {{"min", 17}, {"max", 20}}}},
        {{"id", "fractured.stat_3372524247"}, {"value", {{"min", 38}}}}}),
        "fracture switch lost bounds or submitted both versions");
    const auto unique = query_for(draft, Json::array({{{"rowId", 1}, {"min", 20}}}), "unique");
    expect(unique["stats"][0]["filters"][0]["id"] == "explicit.stat_3917489142", "hidden fracture leaked into unique search");
}

void fracture_group(TradeStatCatalog& catalog) {
    auto draft = read_trade_item("物品类别: 戒指\n稀有度: 魔法\n坚韧的红玉戒指\n--------\n"
        "{ 前缀属性 \"坚韧的\" }\n+38(36-41)% 火焰抗性\n物品稀有度 +20% — 数值不可调整");
    catalog.resolve(draft, {});
    const auto query = query_for(draft, Json::array({{{"rowId", 0}, {"fractured", true},
        {"effects", Json::array({{{"effectId", 0}, {"min", 35}, {"max", 41}}, {{"effectId", 1}, {"min", 5}}})}}}), "magic");
    expect(query.at("type") == "红玉戒指" && query["stats"][0]["filters"] == Json::array({
        {{"id", "fractured.stat_3372524247"}, {"value", {{"min", 35}, {"max", 41}}}},
        {{"id", "fractured.stat_3917489142"}, {"value", {{"min", 20}}}}}),
        "fracture did not switch all effects or changed a locked bound");
}

void partial_fracture(TradeStatCatalog& catalog) {
    auto draft = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n红玉戒指\n--------\n"
        "{ 前缀属性 }\n+38% 火焰抗性\n未能匹配的效果\n"
        "{ 后缀属性 }\n+30% 火焰抗性\n伤害提高 10%");
    catalog.resolve(draft, {});
    const auto rows = trade_draft_state(draft, "1").at("modifiers");
    expect(rows[0].at("canToggleFracture") == true && !rows[1].contains("fractured"),
        "a partial match either hid a usable toggle or allowed losing a selected effect");
    const auto query = query_for(draft, Json::array({{{"rowId", 0}, {"fractured", true}}, {{"rowId", 1}}}));
    const auto& filters = query["stats"][0]["filters"];
    expect(filters.size() == 3 && filters[0]["id"] == "fractured.stat_3372524247" &&
        filters[1]["id"] == "explicit.stat_3372524247" && filters[2]["id"] == "explicit.stat_21",
        "ordinary and fractured instances of a stat were merged");
}

Json preview_item(const Json& item) {
    TradeMarket market([&](auto path, auto, auto, auto, auto) {
        if (path.starts_with("/api/trade/search/")) {
            return TradeHttpResponse{200, R"({"id":"query","result":["1"],"total":1})", {}};
        }
        const Json row{{"id", "1"}, {"listing", {{"price", {{"amount", 1}, {"currency", "chaos"}}}}}, {"item", item}};
        return TradeHttpResponse{200, Json{{"result", Json::array({row})}}.dump(), {}};
    });
    return market.search({"standard", "赤红珠宝", {}, {}}, "verified_session", {}).at("rows")[0].at("item");
}

void fracture_preview() {
    const auto jewel = Json::parse(R"({
        "typeLine":"刺穿的赤红珠宝","rarity":"Magic","ilvl":86,"fractured":true,
        "explicitMods":[{"description":"近战单手武器攻击 +18% 暴击伤害加成","flags":{"fractured":true}}]
    })");
    const auto preview = preview_item(jewel);
    const auto critical = Json::array({"近战单手武器攻击 +18% 暴击伤害加成"});
    expect(preview.contains("fracturedMods") && preview.at("fracturedMods") == critical && !preview.contains("explicitMods"),
        "preview discarded the fractured flag on the crimson jewel's explicit modifier");

    auto mixed = jewel;
    mixed["explicitMods"].push_back({{"description", "+38% 火焰抗性"}});
    mixed["explicitMods"].push_back({{"description", "+20 力量"}, {"flags", {{"fractured", false}}}});
    mixed["implicitMods"] = Json::array({"+15 最大生命"});
    const auto details = preview_item(mixed);
    expect(details.at("fracturedMods") == critical && details.at("implicitMods") == mixed["implicitMods"] &&
        details.at("explicitMods") == Json::array({"+38% 火焰抗性", "+20 力量"}),
        "a fractured item colored other modifiers or duplicated its fractured roll");

    mixed["fracturedMods"] = critical;
    expect(preview_item(mixed) == details, "a separate fracture list duplicated the flagged modifier");
    auto legacy = jewel;
    legacy["explicitMods"] = critical;
    expect(preview_item(legacy) == preview, "single string modifier lost its unambiguous fracture");
    legacy["explicitMods"].push_back("+38% 火焰抗性");
    expect(!preview_item(legacy).contains("fracturedMods"), "item flag guessed which of several modifiers was fractured");
    legacy["fractured"] = false;
    legacy["explicitMods"] = critical;
    expect(!preview_item(legacy).contains("fracturedMods"), "an ordinary jewel acquired a fracture");
}

void unavailable_fracture(TradeStatCatalog& catalog) {
    auto unique = read_trade_item("物品类别: 戒指\n稀有度: 传奇\n星之痕\n红玉戒指\n--------\n{ 传奇属性 }\n+38% 火焰抗性");
    auto plain = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n红玉戒指\n--------\n"
        "{ 后缀属性 \"破碎的\" }\n伤害提高 10%");
    for (auto* draft : {&unique, &plain}) {
        catalog.resolve(*draft, {});
        expect(!trade_draft_state(*draft, "1").at("modifiers")[0].contains("fractured"),
            "unsupported stat, quoted name or unique item enabled fracture");
        try {
            query_for(*draft, Json::array({{{"rowId", 0}, {"fractured", true}}}));
            throw std::logic_error("accepted a forged fracture option");
        } catch (const std::runtime_error& error) {
            expect(std::string_view(error.what()).find("破碎") != std::string_view::npos, "wrong fracture validation error");
        }
    }
    const auto marked = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n红玉戒指\n--------\n"
        "{ 破碎的 后缀属性 }\n+38% 火焰抗性");
    const auto row = trade_draft_state(marked, "1").at("modifiers")[0];
    expect(row.at("fractured") == true && row.at("canToggleFracture") == false && row.at("filterable") == false,
        "unavailable catalog erased the original fracture marker");
}

}

void check_trade_fractures(const poe::TradeRequest& request) {
    poe::TradeStatCatalog catalog(request);
    modifier_source_tags(catalog);
    reflected_gold_ring(catalog);
    fracture_selection(catalog);
    fracture_group(catalog);
    partial_fracture(catalog);
    unavailable_fracture(catalog);
    fracture_preview();
}
