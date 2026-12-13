#include "host/trade_market.hpp"

#include <algorithm>

namespace {

using namespace poe;

void expect(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

Json query_for(const TradeDraft& draft, Json statuses = Json::array(), Json stats = Json::array()) {
    Json query;
    TradeMarket market([&](auto, auto body, auto, auto, auto) {
        query = Json::parse(body).at("query");
        return TradeHttpResponse{200, R"({"id":"query","result":[],"total":0})", {}};
    });
    const Json params{{"rarity", draft.rarity.value_or("any")}, {"stats", std::move(stats)}, {"statusFilters", std::move(statuses)}};
    market.search(prepare_trade_search(draft, "standard", params), "verified_session", {});
    return query;
}

void check_base(const TradeDraft& draft, std::string_view base) {
    const auto query = query_for(draft);
    expect(trade_draft_state(draft, "1").at("item") == base && query.at("type") == base &&
        !query.contains("name") && !query.contains("term"), "the displayed base and exact type query disagree");
}

void equipment_names() {
    check_base(read_trade_item("物品类别: 胸甲\n稀有度: 普通\n精良的 暮光法衣\n--------\n品质: +20%"), "暮光法衣");
    check_base(read_trade_item("物品类别: 胸甲\n稀有度: 普通\n精良的暮光法衣\n--------\n品质: +20%"), "暮光法衣");
    check_base(read_trade_item("物品类别: 戒指\n稀有度: 魔法\n坚韧的红玉戒指\n--------\n"
        "{ 前缀属性 \"坚韧的\" }\n+10 最大生命"), "红玉戒指");
    check_base(read_trade_item("物品类别: 戒指\n稀有度: 魔法\n提耶须之坚韧的红玉戒指\n--------\n"
        "{ 前缀属性 \"坚韧的\" }\n+10 最大生命\n{ 后缀属性 \"提耶须之\" }\n+48% 火焰抗性"), "红玉戒指");
    check_base(read_trade_item("物品类别: 戒指\n稀有度: 魔法\n坚韧的 红玉戒指 提耶须之\n--------\n"
        "{ 后缀属性 \"提耶须之\" }\n+48% 火焰抗性\n{ 前缀属性 \"坚韧的\" }\n+10 最大生命"), "红玉戒指");
    check_base(read_trade_item("物品类别: 戒指\n稀有度: 魔法\n坚韧的红玉戒指\n红玉戒指\n--------\n"
        "{ 前缀属性 \"红玉\" }\n+10 最大生命"), "红玉戒指");
    for (auto rarity : {"魔法", "稀有"}) {
        const auto unknown = read_trade_item(std::string("物品类别: 戒指\n稀有度: ") + rarity +
            "\n精良的 集成戒指\n--------\n未鉴定");
        const auto query = query_for(unknown, {"identified"});
        expect(query.at("type") == "集成戒指" && query["filters"]["misc_filters"]["filters"]["identified"]["option"] == "false" &&
            query["filters"]["type_filters"]["filters"]["rarity"]["option"] == unknown.rarity.value(),
            "unidentified equipment lost its base, rarity or status");
    }
    const auto map = read_trade_item("物品类别: 地图\n稀有度: 魔法\n坚韧的神庙地图\n--------\n{ 前缀属性 \"坚韧的\" }");
    expect(query_for(map).at("term") == "坚韧的神庙地图", "map entered equipment name matching");
}

void catalog_names() {
    unsigned requests = 0;
    TradeItemCatalog catalog([&](auto path, auto body, auto session, auto, auto) {
        ++requests;
        expect(path == "/api/trade/data/items" && body.empty() && session.empty(), "unexpected catalog request");
        return TradeHttpResponse{200, R"({"result":[
            {"id":"accessory","entries":[{"type":"戒指"},{"type":"变戒指"},{"type":"渐变戒指"},{"type":"红玉戒指"},
                {"type":"集成戒指"},{"type":"提耶须之渐变戒指","name":"传奇","text":"传奇","flags":{"unique":true}}]},
            {"id":"gem","entries":[{"type":"提耶须之渐变戒指"}]},
            {"id":"map","entries":[{"type":"提耶须之渐变戒指"}]}]})", {}};
    });
    auto magic = read_trade_item("物品类别: 戒指\n稀有度: 魔法\n提耶须之渐变戒指\n--------\n+48% 火焰抗性");
    catalog.resolve(magic, {});
    check_base(magic, "渐变戒指");
    auto partial = read_trade_item("物品类别: 戒指\n稀有度: 魔法\n坚韧的红玉戒指提耶须之\n--------\n"
        "{ 前缀属性 \"坚韧的\" }\n+10 最大生命\n{ 后缀属性 }\n+48% 火焰抗性");
    catalog.resolve(partial, {});
    check_base(partial, "红玉戒指");
    auto rare = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n集成戒指\n--------\n+45 最大能量护盾");
    catalog.resolve(rare, {});
    check_base(rare, "集成戒指");
    for (auto name : {"未知戒指", "红玉戒指集成戒指"}) {
        auto unknown = read_trade_item(std::string("物品类别: 戒指\n稀有度: 魔法\n") + name + "\n--------\n+10 最大生命");
        catalog.resolve(unknown, {});
        const auto query = query_for(unknown);
        expect(query.at("term") == name && !query.contains("type") && unknown.item == name && !unknown.catalog_warning.empty(),
            "a missing or ambiguous base was guessed");
    }
    expect(requests == 1, "equipment lookup did not reuse the item catalog");
}

void unavailable_catalog() {
    unsigned requests = 0;
    TradeItemCatalog catalog([&](auto, auto, auto, auto, auto) {
        ++requests;
        return TradeHttpResponse{429, {}, {}};
    });
    for (int attempt = 0; attempt < 2; ++attempt) {
        auto draft = read_trade_item("物品类别: 戒指\n稀有度: 魔法\n坚韧的红玉戒指\n--------\n"
            "{ 前缀属性 \"坚韧的\" }\n+10 最大生命\n{ 后缀属性 \"提耶须之\" }\n+48% 火焰抗性");
        draft.catalog_warning = "词缀目录暂不可用。";
        catalog.resolve(draft, {});
        const auto state = trade_draft_state(draft, "1");
        expect(state.at("item") == "坚韧的红玉戒指" && query_for(draft).at("term") == state.at("item") &&
            text(state, "catalogWarning").starts_with("词缀目录暂不可用。") &&
            text(state, "catalogWarning").find("保留原名称") != std::string::npos,
            "unavailable catalog silently removed part of the name or hid the stat warning");
    }
    expect(requests == 1, "rate-limited item catalog was immediately retried");
}

void ring_queries(const TradeRequest& request) {
    TradeStatCatalog stats(request);
    auto magic = read_trade_item("物品类别: 戒指\n稀有度: 魔法\n提耶须之渐变戒指\n--------\n"
        "{ 基底属性 }\n允许的前缀 -3\n允许的后缀 +3\n基底词缀不能改变\n--------\n"
        "{ 后缀属性 \"提耶须之\" (等阶：1) }\n+48(46-48)% 火焰抗性");
    stats.resolve(magic, {});
    check_base(magic, "渐变戒指");
    const auto fire = query_for(magic, Json::array(), Json::array({
        {{"rowId", 0}}, {{"rowId", 1}}, {{"rowId", 2}}, {{"rowId", 3}, {"min", 48}}}));
    expect(fire.at("type") == "渐变戒指" && trade_draft_state(magic, "1")["modifiers"][3]["defaultMin"] == 48 &&
        fire["filters"]["type_filters"]["filters"]["rarity"]["option"] == "magic" &&
        fire["stats"].size() == 1 && fire["stats"][0]["filters"] == Json::array({
            {{"id", "implicit.stat_3182714256"}, {"value", {{"min", -3}}}},
            {{"id", "implicit.stat_718638445"}, {"value", {{"min", 3}}}},
            {{"id", "implicit.stat_532463031"}},
            {{"id", "explicit.stat_3372524247"}, {"value", {{"min", 48}}}}}),
        "magic ring lost its implicit filters or fire resistance minimum");

    auto rare = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤 之眼\n集成戒指\n--------\n"
        "{ 基底属性 }\n允许的前缀 +1\n允许的后缀 -2\n基底词缀不能改变\n前缀幅度提高 50%\n--------\n"
        "{ 前缀属性 }\n+141(121-150) 点闪避值\n{ 前缀属性 }\n+45(44-47) 最大能量护盾\n"
        "{ 前缀属性 }\n攻击附加 11(11-15) - 24(23-27) 基础火焰伤害\n{ 后缀属性 }\n+47(43-50) 力量");
    stats.resolve(rare, {});
    check_base(rare, "集成戒指");
    const auto shield = query_for(rare, Json::array(), Json::array({
        {{"rowId", 0}}, {{"rowId", 1}}, {{"rowId", 2}}, {{"rowId", 3}}, {{"rowId", 5}, {"min", 45}}}));
    expect(shield.at("type") == "集成戒指" && trade_draft_state(rare, "1")["modifiers"][5]["defaultMin"] == 45 &&
        shield["filters"]["type_filters"]["filters"]["rarity"]["option"] == "rare" &&
        shield["stats"].size() == 1 && shield["stats"][0]["filters"] == Json::array({
            {{"id", "implicit.stat_3182714256"}, {"value", {{"min", 1}}}},
            {{"id", "implicit.stat_718638445"}, {"value", {{"min", -2}}}},
            {{"id", "implicit.stat_532463031"}},
            {{"id", "implicit.stat_1794120699"}, {"value", {{"min", 50}}}},
            {{"id", "explicit.stat_3489782002"}, {"value", {{"min", 45}}}}}),
        "rare ring added unchecked modifiers, picked local energy shield, or lost selected filters");
}

void synthesised_names() {
    check_base(read_trade_item("物品类别: 腰带\n稀有度: 魔法\n坚韧的忆境 扣链腰带\n--------\n"
        "{ 前缀属性 \"坚韧的\" }\n+10 最大生命\n--------\n忆境物品"), "扣链腰带");
    const auto belt = read_trade_item("物品类别: 腰带\r\n稀有度: 稀有\r\n责难 束灵\r\n忆境  扣链腰带\r\n--------\r\n"
        "{ 基底属性 }\r\n敏捷提高 15%\r\n--------\r\n忆境物品\r\n");
    const auto state = trade_draft_state(belt, "1");
    const Json selected{{"id", "synthesised_item"}, {"label", "忆境"}, {"selected", true}};
    expect(state.at("item") == "扣链腰带" && std::ranges::count(state.at("statusFilters"), selected) == 1,
        "synthesised name or preselected status missing");
    for (bool checked : {true, false}) {
        const auto query = query_for(belt, checked ? Json::array({"synthesised_item"}) : Json::array());
        expect(query.at("type") == "扣链腰带" && !query.contains("term") &&
            query.at("filters").at("misc_filters").at("filters").at("synthesised_item").at("option") ==
                (checked ? "true" : "false"), "synthesis toggle changed the item name or sent a wrong option");
    }
    const auto unnamed = read_trade_item("物品类别: 珠宝\n稀有度: 传奇\n精良的 忆境 翠绿珠宝\n--------\n未鉴定\n忆境物品");
    expect(unnamed.unique_names && unnamed.unique_names->base_type == "翠绿珠宝" &&
        query_for(unnamed, {"identified", "synthesised_item"}).at("type") == "翠绿珠宝",
        "synthesised unidentified unique could not look up its base");
    const auto ordinary = read_trade_item("物品类别: 戒指\n稀有度: 普通\n忆境 戒指\n--------\n物品描述：忆境物品");
    expect(ordinary.item == "忆境 戒指" &&
        !query_for(ordinary).at("filters").at("misc_filters").at("filters").contains("synthesised_item"),
        "item description triggered a synthesis filter");
}

void foulborn_names() {
    const auto item = read_trade_item("物品类别: 胸甲\n稀有度: 传奇\n秽生幻梦披风\n暮光法衣\n--------\n"
        "{ 基底属性 }\n+10 最大生命\n--------\n{ 秽生传奇词缀 }\n+38% 火焰抗性\n+20 最大魔力");
    const auto query = query_for(item);
    expect(item.item == "幻梦披风 暮光法衣" && query.at("name") == "幻梦披风" && query.at("type") == "暮光法衣",
        "foulborn display and exact name query disagree");
    expect(item.modifiers.size() == 2 && item.modifiers.back().effects.size() == 2 &&
        item.modifiers.back().effects.front().category == "explicit", "foulborn modifier group lost effects");
    const auto both = read_trade_item("物品类别: 戒指\n稀有度: 传奇\n秽生 星之痕\n忆境 红玉戒指\n--------\n"
        "{秽生传奇词缀}\n+38% 火焰抗性\n--------\n忆境物品");
    const auto combined = query_for(both, {"synthesised_item"});
    expect(both.item == "星之痕 红玉戒指" && combined.at("name") == "星之痕" && combined.at("type") == "红玉戒指",
        "unique name and synthesised base were not cleaned independently");
    const auto no_header = read_trade_item("物品类别: 戒指\n稀有度: 传奇\n秽生之眼\n红玉戒指\n--------\n"
        "{ 传奇属性 }\n物品描述：{ 秽生传奇词缀 }");
    expect(query_for(no_header).at("name") == "秽生之眼", "non-header text removed a unique name prefix");
    const auto no_prefix = read_trade_item("物品类别: 戒指\n稀有度: 传奇\n旧秽生之眼\n秽生戒指\n--------\n{ 秽生传奇词缀 }");
    expect(no_prefix.item == "旧秽生之眼 秽生戒指", "removed foulborn from the middle or base type");
    const auto rare = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n秽生戒指\n--------\n{ 秽生传奇词缀 }");
    expect(rare.item == "秽生戒指", "removed foulborn from a non-unique item");
}

}

void check_trade_names(const poe::TradeRequest& request) {
    equipment_names();
    catalog_names();
    unavailable_catalog();
    ring_queries(request);
    synthesised_names();
    foulborn_names();
}
