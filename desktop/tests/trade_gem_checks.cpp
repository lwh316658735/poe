#include "host/trade_lookup.hpp"

#include <thread>

namespace {

using namespace poe;
using namespace std::chrono_literals;

void expect(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

struct MarketFixture {
    std::vector<std::string> paths;
    Json query;
    TradeRequest request = [this](auto path, auto body, auto session, auto, auto) {
        paths.emplace_back(path);
        if (path == "/api/trade/data/items") {
            expect(body.empty() && session.empty(), "item catalog was requested with a body or a credential");
            return TradeHttpResponse{200, R"json({"result":[{"id":"gem","entries":[
          {"type":"火球"},
          {"type":"瓦尔：火球"},
          {"type":"电球"},
          {"type":"瓦尔：电球"},
          {"type":"电球","text":"新星之电球","disc":"alt_x"},
          {"type":"瓦尔：电球","text":"瓦尔：电球 (新星之电球)","disc":"alt_x"},
          {"type":"多重打击(辅)"}
            ]}]})json", {}};
        }
        expect(path.starts_with("/api/trade/search/") && session == "verified_session", "unexpected gem request");
        query = Json::parse(body);
        return TradeHttpResponse{200, R"({"id":"gem-query","total":0,"result":[]})", {}};
    };
    TradeMarket market{request};
};

Json finish_gem_capture(TradeLookup& lookup) {
    const auto deadline = std::chrono::steady_clock::now() + 2s;
    do {
        for (auto& update : lookup.take_updates()) {
            if (update.complete) return std::move(update.state);
        }
        std::this_thread::sleep_for(1ms);
    } while (std::chrono::steady_clock::now() < deadline);
    throw std::runtime_error("gem capture timed out");
}

void skill_gem_lookup() {
    MarketFixture fixture;
    TradeLookup lookup(fixture.request);
    lookup.capture([](auto) {
        return "物品类别: 技能宝石\r\n稀 有 度: 宝石\r\n精良的 火球\r\n--------\r\n"
            "等级: 20 (最大)\r\n品质：+20% (augmented)\r\n--------\r\n"
            "需求:\r\n等级: 70\r\n--------\r\n{ 词缀 }\r\n+38% 火焰抗性\r\n分裂";
    });
    const auto draft = finish_gem_capture(lookup);
    expect(draft.at("gem") == Json{{"level", 20}, {"quality", 20}, {"vaal", false}, {"canSelectVaal", true}} &&
        draft.at("modifiers").empty() && draft.at("rarity") == "any", "skill gem was read as equipment or lost its properties");
    expect(draft.at("statusFilters") == Json::array({
        {{"id", "corrupted"}, {"label", "已腐化"}, {"selected", false}},
        {{"id", "twice_corrupted"}, {"label", "二次腐化"}, {"selected", false}},
    }), "skill gem displayed unrelated equipment statuses");
    expect(fixture.paths == std::vector<std::string>{"/api/trade/data/items"}, "skill gem requested the stat catalog");

    Json params{{"draftId", draft.at("id")}, {"gemVaal", false}, {"statusFilters", Json::array()}};
    fixture.market.search(lookup.prepare_search("standard", params), "verified_session", {});
    const auto& query = fixture.query.at("query");
    expect(query.at("type") == "火球" && !query.contains("term") && !query["filters"].contains("type_filters"),
        "skill gem used a text term or an equipment rarity");
    const auto& filters = query["filters"]["misc_filters"]["filters"];
    expect(filters == Json{{"gem_level", {{"min", 20}, {"max", 20}}}, {"quality", {{"min", 20}, {"max", 20}}},
        {"corrupted", {{"option", "false"}}}, {"twice_corrupted", {{"option", "false"}}}},
        "skill gem did not send exact properties and explicit status options");

    params["gemVaal"] = true;
    fixture.market.search(lookup.prepare_search("standard", params), "verified_session", {});
    expect(fixture.query["query"]["type"] == "瓦尔：火球" &&
        fixture.query["query"]["filters"]["misc_filters"]["filters"]["corrupted"]["option"] == "true",
        "selecting Vaal did not switch to the corrupted Vaal type");
}

void vaal_and_support_gems() {
    MarketFixture fixture;
    TradeItemCatalog catalog(fixture.request);
    const auto named = read_trade_item("物品类别: 技能宝石\n稀有度: 宝石\n瓦尔：火球\n--------\n等级: 21\n--------\n已腐化");
    expect(named.item == "瓦尔：火球" && named.gem->vaal && named.gem->normal.type == "火球",
        "a Vaal name with a colon was mistaken for a property");

    auto transformed = read_trade_item("物品类别: 技能宝石\n稀有度: 宝石\n新星之电球\n--------\n等级: 21\n"
        "--------\n瓦尔：电球\n--------\n二次腐化");
    catalog.resolve(transformed, {});
    const auto state = trade_draft_state(transformed, "1");
    expect(state["gem"] == Json{{"level", 21}, {"quality", 0}, {"vaal", true}, {"canSelectVaal", true}} &&
        state["statusFilters"][0]["selected"] == true && state["statusFilters"][1]["selected"] == true,
        "the secondary Vaal skill or double corruption was not recognized");
    Json params{{"gemVaal", true}, {"statusFilters", {"twice_corrupted"}}};
    fixture.market.search(prepare_trade_search(transformed, "standard", params), "verified_session", {});
    expect(fixture.query["query"]["type"] == Json{{"option", "瓦尔：电球"}, {"discriminator", "alt_x"}} &&
        fixture.query["query"]["filters"]["misc_filters"]["filters"]["quality"] == Json{{"min", 0}, {"max", 0}},
        "the Vaal variant discriminator or zero-quality filter was lost");
    params["gemVaal"] = false;
    fixture.market.search(prepare_trade_search(transformed, "standard", params), "verified_session", {});
    expect(fixture.query["query"]["type"] == Json{{"option", "电球"}, {"discriminator", "alt_x"}} &&
        fixture.query["query"]["filters"]["misc_filters"]["filters"]["corrupted"]["option"] == "true",
        "deselecting Vaal lost the ordinary variant or its double-corruption constraint");

    auto support = read_trade_item("物品类别: 辅助宝石\n稀有度: 宝石\n多重打击（辅）\n--------\n需求:\n等级: 70\n"
        "--------\n可辅助近战攻击技能。");
    catalog.resolve(support, {});
    const auto support_state = trade_draft_state(support, "2");
    expect(support_state["gem"] == Json{{"quality", 0}, {"vaal", false}, {"canSelectVaal", false}} &&
        support_state["statusFilters"].size() == 2 && support_state["modifiers"].empty(),
        "support gem gained a Vaal state, a required level, or affixes");
    const auto search = prepare_trade_search(support, "standard", Json::object());
    expect(search.gem->item_type.type == "多重打击(辅)" && !search.gem->values.level,
        "support gem did not keep its official type or omit the missing level");
}
}

void check_gem_lookup() {
    skill_gem_lookup();
    vaal_and_support_gems();
}
