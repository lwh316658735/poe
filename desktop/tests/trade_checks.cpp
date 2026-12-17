#include "host/hotkeys.hpp"
#include "host/trade_lookup.hpp"
#include "host/trade_price_layout.hpp"
#include "items.hpp"

#include <iostream>

void check_gem_lookup();
void check_trade_names(const poe::TradeRequest& request);
void check_trade_fractures(const poe::TradeRequest& request);
void check_trade_window();
void check_map_analysis();

namespace {

using namespace poe;
using namespace std::chrono_literals;

void expect(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

template<class F>
void expect_error(F check, std::string_view message) {
    try { check(); }
    catch (const std::runtime_error& error) {
        expect(std::string_view(error.what()).find(message) != std::string_view::npos, error.what());
        return;
    }
    throw std::runtime_error("expected a failure");
}

const auto currency = parse_item("物品类别: 可堆叠通货\r\n稀有度: 通货\r\n混沌石\r\n--------\r\n堆叠数量: 1/20");
constexpr auto rare_clipboard =
    "物品类别: 戒指\r\n稀 有 度: 稀有\r\n忧伤 之眼\r\n齿轮戒指\r\n--------\r\n"
    "品质（生命和魔力词缀）： +20% (augmented)\r\n--------\r\n需求:\r\n等级: 60\r\n"
    "--------\r\n物品等级: 85\r\n--------\r\n{ 基底属性 }\r\n允许的前缀 -1\r\n允许的后缀 +1\r\n"
    "基底词缀不能改变 — 数值不可调整\r\n后缀幅度提高 25% — 数值不可调整\r\n--------\r\n"
    "{ 前缀属性 \"电极的\" (等阶：1) }\r\n攻击附加 7(3-7) - 72(68-72) 基础闪电伤害\r\n"
    "{ 前缀属性 \"辐射的\" (等阶：7) — 防御, 能量护盾 ——提高 50% }\r\n+27(27-31) 最大能量护盾\r\n"
    "{ 后缀属性 \"火山之\" (等阶：3) }\r\n+38(36-41)% 火焰抗性\r\n"
    "{ 后缀属性 \"食人之\" (等阶：2) }\r\n每秒再生 34.1(32.1-48) 生命\r\n"
    "{ 后缀属性 \"壮举之\" (等阶：5) }\r\n每击败一名敌人获得61(56-72)点生命\r\n分裂之物\r\n--------\r\n出售获得通货:非绑定";

constexpr auto stat_catalog = R"json({"result":[
    {"id":"explicit","entries":[
        {"id":"explicit.stat_1754445556","text":"攻击附加 # - # 基础闪电伤害"},
        {"id":"explicit.stat_387439868","text":"攻击技能的元素伤害提高 #%"},
        {"id":"explicit.stat_20","text":"伤害降低 #%"},
        {"id":"explicit.stat_21","text":"伤害提高 #%"},
        {"id":"explicit.stat_3372524247","text":"+#% 火焰抗性"},
        {"id":"explicit.stat_3917489142","text":"物品稀有度 +#%"},
        {"id":"explicit.stat_789117908","text":"魔力再生速度提高 #%"},
        {"id":"explicit.stat_174664100","text":"召唤生物的移动速度加快 #%"},
        {"id":"explicit.stat_4052037485","text":"+# 最大能量护盾 (区域)"},
        {"id":"explicit.stat_3489782002","text":"+# 最大能量护盾"},
        {"id":"explicit.stat_4015621042","text":"该装备的能量护盾提高 #% (区域)"},
        {"id":"explicit.stat_3484657501","text":"+# 护甲 (区域)"},
        {"id":"explicit.stat_809229260","text":"+# 护甲"},
        {"id":"explicit.stat_3325883026","text":"每秒再生 # 生命"},
        {"id":"explicit.stat_3695891184","text":"每击败一名敌人获得#点生命"},
        {"id":"explicit.stat_2543977012","text":"+# 力量和智慧"},
        {"id":"explicit.stat_1535626285","text":"+# 力量和智慧"},
        {"id":"explicit.stat_3913936991","text":"所受眩晕击中伤害的 #% 回复为生命"},
        {"id":"explicit.stat_1256719186","text":"生效时间延长 #%"},
        {"id":"explicit.stat_2448920197","text":"效果提高 #%"},
        {"id":"explicit.stat_3529940209","text":"效果提高 #%"},
        {"id":"explicit.stat_3182498570","text":"生效期间，移动速度加快 #%"},
        {"id":"explicit.effect_3232631539","text":"镶嵌的宝石被 # 级 元素穿透（辅） 辅助"}]},
    {"id":"implicit","entries":[
        {"id":"implicit.stat_3917489142","text":"物品稀有度 +#%"},
        {"id":"implicit.stat_3372524247","text":"+#% 火焰抗性"},
        {"id":"implicit.stat_387439868","text":"攻击技能的元素伤害提高 #%"},
        {"id":"implicit.stat_4015621042","text":"该装备的能量护盾提高 #% (区域)"},
        {"id":"implicit.stat_1535626285","text":"+# 力量和智慧"},
        {"id":"implicit.stat_3913936991","text":"所受眩晕击中伤害的 #% 回复为生命"},
        {"id":"implicit.effect_3232631539","text":"镶嵌的宝石被 # 级 元素穿透（辅） 辅助"},
        {"id":"implicit.stat_3182714256","text":"允许的前缀 +#"},
        {"id":"implicit.stat_718638445","text":"允许的后缀 +#"},
        {"id":"implicit.stat_532463031","text":"基底词缀不能改变"},
        {"id":"implicit.stat_1794120699","text":"前缀幅度提高 #%"},
        {"id":"implicit.stat_1033086302","text":"后缀幅度提高 #%"}]},
    {"id":"crafted","entries":[
        {"id":"crafted.stat_3372524247","text":"+#% 火焰抗性"},
        {"id":"crafted.stat_174664100","text":"召唤生物的移动速度加快 #%"}]},
    {"id":"fractured","entries":[
        {"id":"fractured.stat_3372524247","text":"+#% 火焰抗性"},
        {"id":"fractured.stat_3917489142","text":"物品稀有度 +#%"}]}
]})json";
const auto rare = parse_item(rare_clipboard);
const auto magic = parse_item("物品类别: 戒指\n稀 有 度：魔法\n坚韧的红玉戒指\n红玉戒指\n--------\n");

struct MarketFixture {
    std::vector<std::string> paths;
    Json query;
    unsigned status = 200;
    unsigned fetch_status = 200;
    unsigned catalog_status = 200;
    unsigned items_status = 200;
    std::string season = "S31赛季";
    std::string search_id = "query+1";
    bool results_present = true;
    TradeRequest request = [this](auto path, auto body, auto session, auto, auto) { return respond(path, body, session); };
    TradeMarket market{request};

    TradeHttpResponse respond(std::string_view path, std::string_view body, std::string_view session);
    TradeHttpResponse search(std::string_view body);
    Json find(std::string_view item, std::string_view league) {
        return market.search({std::string(league), std::string(item), {}, {}}, "verified_session", {});
    }
};

TradeHttpResponse MarketFixture::respond(std::string_view path, std::string_view body, std::string_view session) {
    paths.emplace_back(path);
    if (path == "/api/trade/data/stats") {
        expect(body.empty() && session.empty(), "stat catalog was requested with a body or a credential");
        return {catalog_status, catalog_status == 200 ? stat_catalog : "", {}};
    }
    if (path == "/api/trade/data/items") {
        expect(body.empty() && session.empty(), "item catalog was requested with a body or a credential");
        if (items_status != 200) return {items_status, {}, {}};
        return {200, R"({"result":[{"id":"jewel","entries":[
          {"type":"翠绿珠宝","text":"翠绿珠宝"},
          {"type":"翠绿珠宝","name":"先祖的远视","text":"先祖的远视 翠绿珠宝","flags":{"unique":true}},
          {"type":"翠绿珠宝","name":"先祖的远视","text":"先祖的远视 翠绿珠宝（遗产）","disc":"legacy","flags":{"unique":true}},
          {"type":"暮光法衣","name":"幻梦披风","text":"幻梦披风 暮光法衣","flags":{"unique":true}}
        ]}]})", {}};
    }
    if (path == "/api/trade/data/leagues") {
        expect(session.empty(), "credentials sent for public leagues");
        return {200, Json{{"result", Json::array({{{"id", season}, {"realm", "pc"}},
            {{"id", "S31赛季（专家）"}, {"realm", "pc"}}, {{"id", "永久"}, {"realm", "pc"}}})}}.dump(), {}};
    }
    expect(session == "verified_session", "protected request lacked the verified session");
    if (path.starts_with("/api/trade/search/")) return search(body);
    if (path.starts_with("/api/trade/fetch/")) {
        if (fetch_status != 200) return {fetch_status, {}, {}};
        return {200, R"({"result":[
          {"id":"2","listing":{"price":{"amount":3,"currency":"divine"}}},
          {"id":"1","listing":{"price":{"amount":2,"currency":"chaos"}},"item":{
            "name":"忧伤之眼","typeLine":"齿轮戒指","stackSize":5,"ilvl":85,
            "descrText":"物品描述","flavourText":["物品故事"],
            "explicitMods":[{"description":"+38% 火焰抗性","hash":"example"},"+27 最大能量护盾"],
            "fractured":true,"fracturedMods":[{"description":"物品稀有度 +20%"},"+35 最大生命"],
            "properties":[{"name":"品质","displayMode":0,"values":[["+20%",1]]}]}},
          {"id":"3","listing":{}},
          {"id":"11","listing":{"price":{"amount":4,"currency":"divine"}},"item":{"baseType":"齿轮戒指","corrupted":true}}
        ]})", {}};
    }
    throw std::runtime_error("unexpected request path");
}

TradeHttpResponse MarketFixture::search(std::string_view body) {
    query = Json::parse(body);
    if (status != 200) return {status, {}, 7s};
    auto ids = Json::array();
    if (results_present) for (int id = 1; id <= 11; ++id) ids.push_back(std::to_string(id));
    return {200, Json{{"id", search_id}, {"total", ids.size()}, {"result", std::move(ids)}}.dump(), {}};
}

void market_searches() {
    MarketFixture fixture;
    expect(rare.name == "齿轮戒指" && magic.name == "红玉戒指", "rare or magic lookup did not use the base name");
    expect(parse_item("物品类别: 戒指\n稀有度: 魔法\n红玉戒指\n--------\n未鉴定").name == "红玉戒指",
        "single-line magic item used text below the separator");
    expect(parse_item("Item Class: Rings\nRarity: Rare\nRuby Ring\n--------\nUnidentified").name == "Ruby Ring",
        "single-line rare item lost its name");
    const auto unidentified = parse_item("Item Class: Rings\nRarity: Unique\nRuby Ring\n--------\nUnidentified");
    expect(unidentified.name == "Ruby Ring" && !unidentified.unique_name, "single-line unique item gained an exact name");
    const auto result = fixture.find(rare.name, "standard");
    expect(fixture.paths.front() == "/api/trade/search/%E6%B0%B8%E4%B9%85", "permanent lookup used a catalog or unencoded league");
    expect(result.at("item") == rare.name, "search results lost the item title");
    expect(fixture.query.at("sort").at("price") == "asc", "official price sorting was not requested");
    expect(fixture.query.at("query").at("filters").empty(), "lookup restricted the available listing types");
    expect(fixture.paths.back() == "/api/trade/fetch/1,2,3,4,5,6,7,8,9,10?query=query%2B1", "fetch was not bounded or encoded");
    const auto& rows = result.at("rows");
    expect(rows.size() == 2 && rows.front().at("currency") == "chaos" && rows.front().at("id") == "1",
        "priced listings lost order or currency, or an unpriced listing was displayed");
    const auto& item = rows.front().at("item");
    expect(item.at("name") == "忧伤之眼" && item.at("typeLine") == "齿轮戒指" && item.at("ilvl") == 85 &&
        item.at("properties")[0].at("values")[0][0] == "+20%" && !item.contains("stackSize") &&
        !item.contains("descrText") && !item.contains("flavourText") &&
        item.at("fractured") == true && item.at("fracturedMods") == Json::array({"物品稀有度 +20%", "+35 最大生命"}) &&
        item.at("explicitMods") == Json::array({"+38% 火焰抗性", "+27 最大能量护盾"}),
        "listing item lost its name, properties or modifiers");

    fixture.results_present = false;
    const auto season = fixture.find(currency.name, "season");
    expect(season.at("league") == fixture.season && season.at("total") == 0 && season.at("rows").empty(), "empty seasonal result failed");
    expect(fixture.query["query"]["term"] == "混沌石", "currency lookup did not use its name");
    for (const auto* item : {&rare, &magic, &unidentified}) {
        fixture.find(item->name, "standard");
        const auto& query = fixture.query.at("query");
        expect(query.at("term") == item->name && !query.contains("name") && !query.contains("type") &&
            !query.at("filters").contains("type_filters"), "query added a base or rarity constraint");
    }
}

void compressed_search_id() {
    MarketFixture fixture;
    // Gzip/Base64url encoding of the full name, base and rarity filters for 幻梦披风.
    fixture.search_id = "H4sIAAAAAAAACqtWSsvMKUktKlayqlYqqSxIjUfiIzGLEosySypBrPyCksz8PCUrpdK8zMLSVKXa2tpa"
        "HaW8xNxUJSulpzt3P1u07FnX6peL-5R0lIpLEkuKlayikYyKjtUB26NkpZSYl6JUGwtRVQq2BW52Yl6lUi1c4bNZ6562dj7bPPXFwsVKtQDxoLQQswAAAA";
    const auto result = fixture.find("幻梦披风 暮光法衣", "standard");
    expect(fixture.paths.back() == "/api/trade/fetch/1,2,3,4,5,6,7,8,9,10?query=" + fixture.search_id &&
        result.at("rows").size() == 2, "the compressed query ID did not reach the listing details request");

    fixture.search_id.clear();
    const auto requests = fixture.paths.size();
    expect_error([&] { fixture.find("幻梦披风 暮光法衣", "standard"); }, "未返回有效的查询编号");
    expect(fixture.paths.size() == requests + 1, "fetch used an empty query ID");
}

void market_failures() {
    MarketFixture fixture;
    fixture.season = "S31赛季（专家）";
    expect_error([&] { fixture.find(currency.name, "season"); }, "无法确认当前普通赛季");
    fixture.season = "S32赛季";
    expect(fixture.find(currency.name, "season").at("league") == fixture.season,
        "missing season did not refresh after rollover");
    fixture.status = 404;
    expect_error([&] { fixture.find(currency.name, "season"); }, "赛季可能已变化");
    fixture.status = 200;
    fixture.season = "S33赛季";
    expect(fixture.find(currency.name, "season").at("league") == fixture.season,
        "stale league was not refreshed");
    fixture.status = 401;
    expect_error([&] { fixture.find(currency.name, "standard"); }, "登录已失效");
    fixture.status = 429;
    expect_error([&] { fixture.find(currency.name, "standard"); }, "7 秒后重试");
    const auto requests = fixture.paths.size();
    expect_error([&] { fixture.find(currency.name, "standard"); }, "请求受限");
    expect(fixture.paths.size() == requests, "cooldown issued a new request");
}

void shortcut_settings() {
    const Json settings{{"left_hotkey", "f1"}, {"task_control_hotkey", "alt+d"}};
    Hotkeys::validate_changes(settings, {{"log_level", 2}});
    Hotkeys::validate_changes(settings, {{"trade_hotkey", "ctrl+d"}});
    Hotkeys::validate_changes(settings, {{"trade_hotkey", ""}});
    Hotkeys::validate_changes(settings, {{"ocr_hotkey", "ctrl+f4"}});
    Hotkeys::validate_changes(settings, {{"ocr_hotkey", ""}});
    expect_error([&] { Hotkeys::validate_changes(settings, {{"ocr_hotkey", "f1"}}); }, "左键连点");
    expect_error([&] { Hotkeys::validate_changes(settings, {{"trade_hotkey", "F4"}}); }, "自动药剂启停");
    expect_error([&] { Hotkeys::validate_changes(settings, {{"ocr_hotkey", "escape"}}); }, "紧急停止键");
    expect_error([&] { Hotkeys::validate_changes(settings, {{"trade_hotkey", "ALT+D"}}); }, "全部定时任务");
    expect_error([&] { Hotkeys::validate_changes(settings, {{"trade_hotkey", "alt+escape"}}); }, "紧急停止键");
    expect_error([&] { Hotkeys::validate_changes(settings, {{"trade_hotkey", "home"}}); }, "显示或隐藏主窗口");
    expect_error([&] { Hotkeys::validate_changes(settings, {{"trade_hotkey", "ctrl+up"}}); }, "上一个任务");
}

void price_window_layout() {
    const SIZE compact{trade_price_compact_width, 218};
    const SIZE detailed{trade_price_draft_size.cx, 550};

    const RECT desktop{0, 0, 1920, 1040};
    const POINT center{700, 450};
    const auto right = trade_price_bounds(desktop, center, detailed, 96);
    expect(right.left == center.x + 20 && right.right - right.left == detailed.cx &&
        right.top + detailed.cy / 2 == center.y,
        "popup was not vertically centered to the right of the pointer");
    const auto corner = trade_price_bounds(desktop, {1890, 1020}, detailed, 96);
    expect(corner.right == 1870 && corner.top >= 10 && corner.bottom == 1030,
        "popup did not move left and inside the work area near the bottom-right corner");

    const auto above = trade_price_bounds({0, 0, 620, 930}, {300, 810}, detailed, 96);
    const auto below = trade_price_bounds({0, 0, 620, 930}, {300, 390}, {500, 350}, 96);
    expect(above.bottom == 790 && below.top == 410 && below.bottom <= 920,
        "narrow monitor did not use the available area above or below the pointer");
    const auto reduced = trade_price_bounds({0, 0, 900, 610}, {490, 260}, detailed, 96);
    expect(reduced.right == 470 && reduced.left == 10 && reduced.bottom <= 600,
        "moderate work area did not shrink the popup while leaving the pointer clear");
    const SIZE results_size{trade_price_results_width, 340};
    const auto results = trade_price_bounds({0, 0, 1280, 900}, {640, 350}, results_size, 96, trade_price_results_side_width);
    expect(results.top == 370 && results.right - results.left == trade_price_results_width,
        "results shrank to one column even though the work area had space below the pointer");
    const auto nearly_full = trade_price_bounds(desktop, center, {500, 970}, 96);
    const auto full = trade_price_bounds(desktop, center, {500, 1400}, 96);
    const auto full_narrow = trade_price_bounds({0, 0, 620, 930}, {300, 390}, {500, 1200}, 96);
    expect(nearly_full.bottom - nearly_full.top == 970 && full.top == 10 && full.bottom == 1030 &&
        full_narrow.top == 10 && full_narrow.bottom == 920, "tall content did not use the full available screen height");

    const POINT secondary_cursor{-1100, 580};
    const auto secondary = trade_price_bounds({-2560, -120, 0, 1320}, secondary_cursor, compact, 144);
    expect(secondary.right == secondary_cursor.x - 30 && secondary.right - secondary.left == 576 &&
        secondary.bottom - secondary.top == 327, "secondary monitor did not use its coordinates and DPI");
    const auto empty = trade_price_bounds({}, {}, compact, 96);
    expect(IsRectEmpty(&empty), "empty work area returned an invalid popup layout");
}

void preview_window_layout() {
    const SIZE preferred{360, 340};
    const RECT desktop{0, 0, 1920, 1040};
    const RECT centered{500, 180, 1400, 740};
    const auto right = trade_preview_bounds(desktop, centered, 470, preferred, 96);
    expect(right.left >= centered.right && right.right - right.left == preferred.cx,
        "detail did not use the open space to the right");

    const RECT secondary{-2560, 0, 0, 1440};
    const RECT near_right{-1100, 100, -20, 950};
    const auto left = trade_preview_bounds(secondary, near_right, 500, preferred, 144);
    expect(left.right <= near_right.left && left.right - left.left == 540 && left.left >= secondary.left,
        "detail overlapped the popup or ignored the secondary monitor's DPI");

    const RECT narrow{0, 0, 720, 700};
    const RECT low_popup{8, 240, 712, 620};
    const auto above = trade_preview_bounds(narrow, low_popup, 520, preferred, 96);
    expect(above.bottom <= low_popup.top && above.top >= narrow.top && !IsRectEmpty(&above), "detail failed to fit above the popup");
    const RECT high_popup{8, 48, 712, 460};
    const auto below = trade_preview_bounds(narrow, high_popup, 430, preferred, 96);
    expect(below.top >= high_popup.bottom && below.bottom <= narrow.bottom && !IsRectEmpty(&below),
        "detail failed to fit below the popup");
    const auto full = trade_preview_bounds(narrow, {8, 8, 712, 692}, 520, preferred, 96);
    expect(IsRectEmpty(&full), "detail overlapped a popup that filled the work area");
}

std::vector<TradeLookupUpdate> finish(TradeLookup& lookup) {
    std::vector<TradeLookupUpdate> output;
    const auto deadline = std::chrono::steady_clock::now() + 2s;
    do {
        auto updates = lookup.take_updates();
        for (auto& update : updates) output.push_back(std::move(update));
        if (!lookup.busy()) return output;
        std::this_thread::sleep_for(1ms);
    } while (std::chrono::steady_clock::now() < deadline);
    throw std::runtime_error("trade lookup timed out");
}

Json capture_ring(TradeLookup& lookup) {
    lookup.capture([](auto) { return rare_clipboard; });
    return finish(lookup).back().state;
}

void lookup_more_listings() {
    MarketFixture fixture;
    TradeLookup lookup(fixture.request);
    const auto draft = capture_ring(lookup);
    Json params{{"draftId", draft.at("id")}, {"rarity", "rare"}, {"stats", Json::array()}};
    lookup.search(lookup.prepare_search("standard", params), {"verified_session", 1});
    const auto first = finish(lookup).back().state;
    expect(first.at("hasMore") == true && first.at("rows").size() == 2,
        "skipped unpriced listings incorrectly exhausted the available IDs");

    fixture.fetch_status = 401;
    lookup.search(MoreTradeListings{}, {"verified_session", 1});
    const auto expired = finish(lookup).back();
    expect(expired.state.at("status") == "moreError" && expired.rejected_session == 1 &&
        expired.retry && std::holds_alternative<MoreTradeListings>(*expired.retry),
        "an expired session lost the pending page");
    fixture.fetch_status = 200;
    lookup.search(*expired.retry, {"verified_session", 2}, false);
    const auto second = finish(lookup).back().state;
    constexpr auto next_path = "/api/trade/fetch/11?query=query%2B1";
    expect(fixture.paths.size() == 5 && fixture.paths[3] == next_path && fixture.paths[4] == next_path &&
        second.at("hasMore") == false && second.at("rows").size() == 3 && second.at("rows")[0] == first.at("rows")[0] &&
        second.at("rows").back().at("id") == "11" && second.at("rows").back().at("item").at("corrupted") == true,
        "next page changed the original results, repeated the search or skipped listings");

    fixture.results_present = false;
    lookup.search(lookup.prepare_search("standard", params), {"verified_session", 2});
    const auto replacement = finish(lookup).back().state;
    expect(replacement.at("hasMore") == false && replacement.at("rows").empty(), "new search kept an old page");
}

Json fire_filter(const Json& draft) {
    return {{"draftId", draft.at("id")}, {"rarity", "magic"},
        {"stats", Json::array({{{"rowId", 6}, {"min", 38}}, {{"rowId", 2}}})}};
}

void lookup_filters() {
    MarketFixture fixture;
    TradeLookup lookup(fixture.request);
    const auto draft = capture_ring(lookup);
    expect(fixture.paths == std::vector<std::string>{"/api/trade/data/stats"}, "capture queried the marketplace");
    const auto& mods = draft.at("modifiers");
    expect(draft.at("item") == "齿轮戒指" && draft.at("rarity") == "rare" && mods.size() == 9 &&
        draft.at("modifierMode") == "selected", "equipment draft lost modifiers or their initial selection");
    for (std::size_t row = 0; row < mods.size(); ++row) {
        const auto section = row < 4 ? "base" : (row < 6 ? "prefix" : "suffix");
        expect(mods[row].at("section") == section && !mods[row].contains("header"),
            "draft did not separate base effects, prefixes and suffixes");
    }
    expect(!mods[0].contains("defaultMin") && !mods[2].contains("defaultMin") && !mods[3].contains("defaultMin") &&
        mods[4].at("defaultMin") == 39.5 && mods[6].at("text") == "+38(36-41)% 火焰抗性" &&
        mods[6].at("defaultMin") == 38 && mods[7].at("defaultMin") == 34.1 && mods[8].at("defaultMin") == 61,
        "numeric rolls or modifier categories were not preserved");
    expect(mods[2].at("text") == "基底词缀不能改变" && mods[2].at("boundsLocked") == true &&
        mods[3].at("text") == "后缀幅度提高 25%" && mods[3].at("boundsLocked") == true && mods[6].at("boundsLocked") == false,
        "fixed-value annotations were displayed or the wrong bounds were locked");
    const auto params = fire_filter(draft);
    lookup.search(lookup.prepare_search("standard", params), {"verified_session", 6});
    expect_error([&] { lookup.prepare_search("standard", params); }, "等待当前");
    const auto results = finish(lookup);
    expect(results.size() == 2 && results.front().state.at("status") == "searching" && results.back().state.at("status") == "result" &&
        results.back().state.at("item") == "齿轮戒指" && fixture.query.at("query").at("type") == "齿轮戒指",
        "lookup did not use the base name for the popup and exact type query");
    const auto& query = fixture.query.at("query");
    const auto& stats = query.at("stats").at(0);
    const auto& filters = stats.at("filters");
    expect(query["filters"]["type_filters"]["filters"]["rarity"]["option"] == "magic" && stats.at("type") == "and" &&
        filters.size() == 2 && filters[0].at("id") == "explicit.stat_3372524247" &&
        filters[0].at("value") == Json{{"min", 38}} && !filters[1].contains("value"), "submitted filters were altered");

    auto invalid = params;
    invalid["stats"][0]["max"] = 37;
    expect_error([&] { lookup.prepare_search("standard", invalid); }, "下限不能大于上限");
    invalid["stats"] = Json::array({{{"rowId", mods.size()}}});
    expect_error([&] { lookup.prepare_search("standard", invalid); }, "词缀选项已失效");
    const auto next = capture_ring(lookup);
    expect(next.at("id") != draft.at("id") && fixture.paths.size() == 3, "draft replacement did not reuse the catalog");
    expect_error([&] { lookup.prepare_search("standard", params); }, "物品信息已失效");
    lookup.capture([](auto) { return "物品类别: 珠宝\n稀有度: 魔法\n坚韧的翠绿珠宝\n--------\n+20% 火焰抗性"; });
    const auto jewel = finish(lookup).back().state;
    expect(jewel.at("item") == "翠绿珠宝" && fixture.paths.back() == "/api/trade/data/items",
        "a magic item without affix titles skipped the item catalog");
}

void fixed_and_duplicate_bounds() {
    MarketFixture fixture;
    TradeStatCatalog catalog(fixture.request);
    auto draft = read_trade_item(rare_clipboard);
    catalog.resolve(draft, {});
    draft.modifiers.push_back(draft.modifiers[6]);
    Json params{{"rarity", "any"}, {"stats", Json::array({{{"rowId", 0}, {"min", 0}, {"max", 1}},
        {{"rowId", 3}, {"min", 0}, {"max", 1}}, {{"rowId", 6}, {"min", 30}, {"max", 45}},
        {{"rowId", 9}, {"min", 38}, {"max", 42}}})}};
    const auto search = prepare_trade_search(draft, "standard", params);
    expect(search.stats.size() == 3 && search.stats[0].min == -1 && !search.stats[0].max &&
        search.stats[1].min == 25 && !search.stats[1].max, "submission overwrote a fixed bound or a roll without a range");
    expect(search.stats[2].min == 38 && search.stats[2].max == 42, "identical selected stats did not share a filter");
    params["stats"][2]["max"] = 35;
    expect_error([&] { prepare_trade_search(draft, "standard", params); }, "数值范围有冲突");
}

void matching_stat_candidates() {
    MarketFixture fixture;
    TradeStatCatalog catalog(fixture.request);
    auto draft = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n红玉戒指\n--------\n"
        "{ 后缀属性 }\n+40(35-42) 力量和智慧\n{ 后缀属性 }\n+38(36-41)% 火焰抗性\n"
        "{ 后缀属性 }\n测试目录中缺失的效果");
    catalog.resolve(draft, {});
    const auto ready = trade_draft_state(draft, "1");
    const auto& rows = ready.at("modifiers");
    expect(rows[0].at("filterable") == true && rows[0].at("defaultMin") == 40 &&
        rows[2].at("filterable") == false, "matching candidates were discarded or unknown text became selectable");
    const auto search = prepare_trade_search(draft, "standard", {{"rarity", "rare"},
        {"stats", Json::array({{{"rowId", 0}, {"min", 38}, {"max", 42}}, {{"rowId", 1}, {"min", 38}}})}});
    fixture.market.search(search, "verified_session", {});
    const auto& groups = fixture.query["query"]["stats"];
    const Json range{{"min", 38}, {"max", 42}};
    expect(groups.size() == 2 && groups[0]["type"] == "and" && groups[0]["filters"].size() == 1 &&
        groups[0]["filters"][0]["id"] == "explicit.stat_3372524247", "an independent selection failed to remain mandatory");
    expect(groups[1]["type"] == "count" && groups[1]["value"] == Json{{"min", 1}} &&
        groups[1]["filters"] == Json::array({{{"id", "explicit.stat_1535626285"}, {"value", range}},
            {{"id", "explicit.stat_2543977012"}, {"value", range}}}),
        "official candidates were not submitted as alternatives with the selected bounds and source");
    expect_error([&] {
        prepare_trade_search(draft, "standard", {{"rarity", "rare"}, {"stats", Json::array({{{"rowId", 2}}})}});
    }, "暂不可筛选");
}

void localized_unique_stat_matching() {
    MarketFixture fixture;
    TradeStatCatalog catalog(fixture.request);
    auto jewel = read_trade_item("物品类别: 珠宝\n稀有度: 传奇\n血痕\n赤红珠宝\n--------\n{ 传奇属性 }\n"
        "所受眩晕击中伤害的 28(20-30)% 回复为生命");
    catalog.resolve(jewel, {});
    auto weapon = read_trade_item("物品类别: 短杖\n稀有度: 传奇\n苦梦〖仿品〗\n影语短杖\n--------\n{ 传奇属性 }\n"
        "此物品上的技能石受到 15 级的元素穿透辅助");
    catalog.resolve(weapon, {});
    const auto jewel_query = prepare_trade_search(jewel, "standard", {{"rarity", "unique"},
        {"stats", Json::array({{{"rowId", 0}, {"min", 28}}})}});
    const auto weapon_query = prepare_trade_search(weapon, "standard", {{"rarity", "unique"},
        {"stats", Json::array({{{"rowId", 0}}})}});
    expect(jewel_query.stats[0].min == 28 &&
        weapon.modifiers[0].text() == "此物品上的技能石受到 15 级的元素穿透辅助" &&
        weapon_query.stats[0].min == 15, "localized modifier lookup lost the roll or displayed wording");
    fixture.market.search(weapon_query, "verified_session", {});
    const auto& filters = fixture.query["query"]["stats"][0]["filters"];
    expect(filters.size() == 1 && filters[0]["id"] == "explicit.effect_3232631539" &&
        filters[0]["value"] == Json{{"min", 15}}, "fixed support gem level became an incorrect market condition");
}

void local_stat_matching() {
    MarketFixture fixture;
    TradeStatCatalog catalog(fixture.request);
    auto draft = read_trade_item("物品类别: 胸甲\n稀有度: 稀有\n忧伤之眼\n咒者长衣\n--------\n"
        "{ 前缀属性 }\n该装备的能量护盾提高 161(150-200)%\n"
        "{ 前缀属性 }\n+25(20-30) 护甲\n{ 前缀属性 }\n+26(20-30) 护甲 (区域)");
    catalog.resolve(draft, {});
    const auto state = trade_draft_state(draft, "1");
    const auto& rows = state.at("modifiers");
    expect(rows.size() == 3 && rows[0].at("text") == "该装备的能量护盾提高 161(150-200)%" &&
        rows[0].at("filterable") == true && rows[0].at("defaultMin") == 161,
        "a catalog-only local label disabled the modifier or changed its display");
    expect(draft.modifiers[1].effects.front().stat_ids == std::vector<std::string>{"explicit.stat_809229260"} &&
        draft.modifiers[2].effects.front().stat_ids == std::vector<std::string>{"explicit.stat_3484657501"},
        "a local label obscured a more precise match");
    const auto search = prepare_trade_search(draft, "standard", {{"rarity", "rare"},
        {"stats", Json::array({{{"rowId", 0}, {"min", 161}}})}});
    fixture.market.search(search, "verified_session", {});
    const auto& filters = fixture.query["query"]["stats"][0]["filters"];
    expect(filters == Json::array({{{"id", "explicit.stat_4015621042"}, {"value", {{"min", 161}}}}}),
        "search did not keep the correct source and threshold for the local modifier");
}

void roll_range_visibility() {
    MarketFixture fixture;
    TradeStatCatalog catalog(fixture.request);
    auto draft = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n红玉戒指\n--------\n"
        "{ 后缀属性 }\n+35(35)% 火焰抗性\n{ 后缀属性 }\n+38（36–41）% 火焰抗性\n"
        "{ 后缀属性 }\n+38(36-41)% 火焰抗性 — 数值不可调整");
    catalog.resolve(draft, {});
    const auto ready = trade_draft_state(draft, "1");
    const auto& rows = ready.at("modifiers");
    expect(rows.size() == 3 && rows[0].at("filterable") == true && !rows[0].contains("defaultMin") &&
        rows[1].at("defaultMin") == 38 && rows[1].at("boundsLocked") == false &&
        rows[2].at("defaultMin") == 38 && rows[2].at("boundsLocked") == true,
        "single-value annotations, localized ranges, or fixed ranges were presented incorrectly");
}

void multiline_affix_with_fixed_effect() {
    auto draft = read_trade_item("物品类别: 功能药剂\n稀有度: 魔法\n启蒙师的 水银药剂 野兔之\n水银药剂\n--------\n"
        "{ 前缀属性 \"启蒙师的\" (等阶：3) }\n生效时间缩短 33(38-33)%\n效果提高 25%\n"
        "{ 后缀属性 \"野兔之\" (等阶：3) — 速度 }\n生效期间，移动速度加快 28(6-8)%");
    const auto parsed = trade_draft_state(draft, "1").at("modifiers");
    expect(parsed.size() == 2 && parsed[0].at("section") == "prefix" && parsed[1].at("section") == "suffix" &&
        parsed[0].at("text") == "生效时间缩短 33(38-33)%\n效果提高 25%" &&
        parsed[0].at("effects").size() == 2 && parsed[0].at("filterable") == false,
        "the copied heading did not group its effects before stat lookup");

    MarketFixture fixture;
    TradeStatCatalog catalog(fixture.request);
    catalog.resolve(draft, {});
    const auto rows = trade_draft_state(draft, "1").at("modifiers");
    const auto& effects = rows[0].at("effects");
    expect(rows.size() == 2 && rows[0].at("filterable") == true && effects[0].at("defaultMin") == -33 &&
        effects[1].at("filterable") == true && !effects[1].contains("defaultMin") &&
        rows[1].at("defaultMin") == 28, "independent effects split the affix or exposed a fixed roll");

    const Json selection{{"rowId", 0}, {"effects", Json::array({{{"effectId", 0}, {"min", -34}}, {{"effectId", 1}}})}};
    const auto search = prepare_trade_search(draft, "standard", {{"rarity", "magic"}, {"stats", Json::array({selection})}});
    fixture.market.search(search, "verified_session", {});
    const auto& groups = fixture.query.at("query").at("stats");
    expect(groups.size() == 2 && groups[0].at("filters") ==
        Json::array({{{"id", "explicit.stat_1256719186"}, {"value", {{"min", -34}}}}}) &&
        groups[1].at("type") == "count" && groups[1].at("value") == Json{{"min", 1}} &&
        groups[1].at("filters") == Json::array({
            {{"id", "explicit.stat_2448920197"}, {"value", {{"min", 25}}}},
            {{"id", "explicit.stat_3529940209"}, {"value", {{"min", 25}}}}}),
        "selecting the prefix did not require its duration and effect without the suffix");
}

void reduced_stat_matching() {
    MarketFixture fixture;
    TradeStatCatalog catalog(fixture.request);
    auto draft = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n集成戒指\n--------\n"
        "{ 前缀属性 \"释放的\" }\n攻击技能的元素伤害降低 66(-31--36)%\n"
        "{ 后缀属性 }\n伤害降低 13(12-15)%");
    catalog.resolve(draft, {});
    const auto ready = trade_draft_state(draft, "1");
    const auto& rows = ready.at("modifiers");
    expect(rows.size() == 2 && rows[0].at("section") == "prefix" && rows[0].at("filterable") == true &&
        rows[0].at("text") == "攻击技能的元素伤害降低 66(-31--36)%" && rows[0].at("defaultMin") == -66,
        "clipboard reduction did not become a negative market roll");
    expect(rows[1].at("section") == "suffix" && draft.modifiers[1].effects.front().stat_ids == std::vector<std::string>{"explicit.stat_20"} &&
        rows[1].at("defaultMin") == 13, "signed fallback overrode a literal catalog match");
    const auto query = prepare_trade_search(draft, "standard", {{"rarity", "rare"},
        {"stats", Json::array({{{"rowId", 0}, {"min", -66}}})}});
    fixture.market.search(query, "verified_session", {});
    const auto& stat = fixture.query["query"]["stats"][0]["filters"][0];
    expect(stat.at("id") == "explicit.stat_387439868" && stat["value"].at("min") == -66,
        "query did not send the official signed attack damage stat");
}

void catalog_failure() {
    MarketFixture fixture;
    fixture.catalog_status = 429;
    TradeLookup lookup(fixture.request);
    const auto draft = capture_ring(lookup);
    expect(!draft.at("catalogWarning").get<std::string>().empty() && draft.at("modifiers").size() == 9 &&
        draft.at("modifiers")[6].at("filterable") == false, "unavailable catalog hid the copied modifiers");
    lookup.search(lookup.prepare_search("standard", {{"draftId", draft.at("id")}, {"rarity", "any"},
        {"stats", Json::array()}}), {"verified_session", 6});
    expect(finish(lookup).back().state.at("status") == "result" && !fixture.query["query"]["filters"].contains("type_filters"),
        "unavailable catalog blocked the unfiltered lookup");
    capture_ring(lookup);
    expect(fixture.paths.size() == 3, "catalog rate limit caused immediate retries");
}

void unsupported_trade_categories() {
    constexpr std::string_view items[]{
        "物品类别: 地图碎片\r\n稀有度: 普通\r\n凡人的哀伤\r\n--------\r\n可以在地图装置中使用。",
        "Item Class: Map Fragments\nRarity: Normal\nMortal Grief\n--------\nUse this item in a Map Device.",
        "物品类别：通货\n稀有度: 通货\n混沌石\n--------\n右键点击此物品，然后左键点击一件稀有物品。",
        "物品类别: 可堆叠通货\n稀有度: 通货\n混沌石\n--------\n堆叠数量: 2/20\n--------\n重新随机化一件稀有物品的词缀",
        "Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nReforges a rare item.",
        "Rarity: Currency\nChaos Orb\n--------\nReforges a rare item.",
        "物品类别: 可堆叠通货\r\n稀 有 度: 通货",
    };
    MarketFixture fixture;
    TradeLookup lookup(fixture.request);
    for (const auto item : items) {
        lookup.capture([item](auto) { return std::string(item); });
        const auto updates = finish(lookup);
        expect(updates.size() == 1 && updates.front().complete && updates.front().state.is_null() && fixture.paths.empty(),
            "map fragments or currency produced a visible update or sent a request");
        const Json params{{"draftId", "1"}, {"rarity", "normal"}, {"stats", Json::array()}};
        expect_error([&] { lookup.prepare_search("standard", params); }, "物品信息已失效");
        expect_error([&] { prepare_trade_search(read_trade_item(item), "standard", params); }, "该物品类别不提供查价");
    }
    expect(capture_ring(lookup).at("status") == "ready" && fixture.paths == std::vector<std::string>{"/api/trade/data/stats"},
        "skipping unsupported items interfered with the next supported lookup");
}

void no_modifier_rarity_defaults() {
    MarketFixture fixture;
    const auto map = read_trade_item("物品类别: 地图\n稀有度: 普通\n海滨山丘\n--------\n地图阶级: 16");
    const auto ring = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n齿轮戒指\n--------\n物品等级: 85");
    const auto unique = read_trade_item("物品类别: 胸甲\n稀有度: 传奇\n幻梦披风\n暮光法衣\n--------\n物品等级: 85");
    const Json params{{"rarity", "unique"}, {"stats", Json::array()}};
    expect(trade_draft_state(ring, "1").at("rarity") == "normal" &&
        trade_draft_state(map, "2").at("rarity") == "normal", "modifier-free items did not default to normal");
    expect(trade_draft_state(unique, "3").at("rarity") == "unique", "no visible modifiers unlocked a unique item's rarity");
    fixture.market.search(prepare_trade_search(map, "standard", params), "verified_session", {});
    expect(fixture.query["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "normal",
        "a map without modifiers accepted a different rarity");
}

void unique_lookup_and_season_retry() {
    MarketFixture fixture;
    TradeLookup lookup(fixture.request);
    lookup.capture([](auto) {
        return "物品类别: 胸甲\n稀有度: 传奇\n幻梦披风\n暮光法衣\n--------\n"
            "{ 传奇属性 }\n镶嵌的宝石被 30 级 释出（辅） 辅助\n"
            "{ 传奇属性 }\n该装备的能量护盾提高 125(100-150)%\n"
            "{ 传奇属性 }\n每镶嵌一颗技能宝石，镶嵌的宝石造成的伤害总增 20%\n"
            "{ 传奇属性 }\n镶嵌的辅助宝石不生效";
    });
    const auto draft = finish(lookup).back().state;
    Json params{{"draftId", draft.at("id")}, {"rarity", "normal"}, {"stats", Json::array()}, {"statusFilters", Json::array()}};
    constexpr auto full_name = "幻梦披风 暮光法衣";
    expect(draft.at("item") == full_name && draft.at("rarity") == "unique", "the popup lost the full name or rarity");
    fixture.results_present = false;
    lookup.search(lookup.prepare_search("standard", params), {"verified_session", 1});
    const auto empty = finish(lookup).back().state;
    const auto initial_query = fixture.query;
    const auto& query = initial_query.at("query");
    const Json unchecked{{"corrupted", {{"option", "false"}}}, {"twice_corrupted", {{"option", "false"}}},
        {"split", {{"option", "false"}}}, {"identified", {{"option", "true"}}}};
    const Json expected_filters{{"type_filters", {{"filters", {{"rarity", {{"option", "unique"}}}}}}},
        {"misc_filters", {{"filters", unchecked}}}};
    expect(empty.at("league") == "永久" && empty.at("total") == 0 && empty.at("item") == full_name &&
        query.at("name") == "幻梦披风" && query.at("type") == "暮光法衣" && !query.contains("term") &&
        query.at("filters") == expected_filters && query["stats"][0]["filters"].empty(),
        "unique search did not select the exact item with locked rarity and unchecked statuses");
    expect(fixture.paths == std::vector<std::string>{"/api/trade/data/stats", "/api/trade/search/%E6%B0%B8%E4%B9%85"},
        "an empty permanent result searched another league automatically");

    params["league"] = "season";
    fixture.results_present = true;
    lookup.search(lookup.prepare_search("standard", params), {"verified_session", 1});
    const auto seasonal = finish(lookup).back().state;
    expect(seasonal.at("league") == "S31赛季" && seasonal.at("total") == 11 && fixture.query == initial_query &&
        fixture.paths[2] == "/api/trade/data/leagues" && fixture.paths[3] == "/api/trade/search/S31%E8%B5%9B%E5%AD%A3",
        "a one-time seasonal search lost the original filters or selected the wrong league");
}

void item_status_filters() {
    MarketFixture fixture;
    TradeLookup lookup(fixture.request);
    lookup.capture([](auto) {
        return "物品类别: 戒指\r\n稀有度: 稀有\r\n忧伤之眼\r\n齿轮戒指\r\n--------\r\n"
            "{ 后缀属性 }\r\n+38(36-41)% 火焰抗性\r\n--------\r\n已复制\r\n二次腐化\r\n分裂之物";
    });
    const auto draft = finish(lookup).back().state;
    const auto& statuses = draft.at("statusFilters");
    expect(statuses.size() == 5 && draft.at("modifiers").size() == 1 &&
        statuses[0].at("selected") == true && statuses[1].at("selected") == true &&
        statuses[2].at("selected") == true && statuses[3].at("selected") == false &&
        statuses[4].at("selected") == false, "status text became an affix or misidentified a split item");

    Json params{{"draftId", draft.at("id")}, {"rarity", "rare"},
        {"stats", Json::array({{{"rowId", 0}, {"min", 38}}})},
        {"statusFilters", {"mirrored", "corrupted", "twice_corrupted", "split", "identified"}}};
    fixture.market.search(lookup.prepare_search("standard", params), "verified_session", {});
    const Json expected{{"mirrored", {{"option", "true"}}}, {"corrupted", {{"option", "true"}}},
        {"twice_corrupted", {{"option", "true"}}}, {"split", {{"option", "true"}}}, {"identified", {{"option", "false"}}}};
    expect(fixture.query["query"]["filters"]["misc_filters"]["filters"] == expected &&
        fixture.query["query"]["stats"][0]["filters"].empty(), "unidentified search applied visible item modifiers");
    params["statusFilters"] = Json::array({"twice_corrupted"});
    fixture.market.search(lookup.prepare_search("standard", params), "verified_session", {});
    Json unchecked{{"mirrored", {{"option", "false"}}}, {"corrupted", {{"option", "false"}}},
        {"twice_corrupted", {{"option", "true"}}}, {"split", {{"option", "false"}}}, {"identified", {{"option", "true"}}}};
    expect(fixture.query["query"]["filters"]["misc_filters"]["filters"] == unchecked,
        "visible unchecked statuses were not sent as false or required identification");
    expect(fixture.query["query"]["stats"][0]["filters"] ==
        Json::array({{{"id", "explicit.stat_3372524247"}, {"value", {{"min", 38}}}}}),
        "removing the unidentified condition lost the selected modifier");
    params["statusFilters"] = Json::array();
    fixture.market.search(lookup.prepare_search("standard", params), "verified_session", {});
    unchecked["twice_corrupted"]["option"] = "false";
    expect(fixture.query["query"]["filters"]["misc_filters"]["filters"] == unchecked, "cleared status filter was omitted");
    params["statusFilters"] = Json::array({"fractured_item"});
    expect_error([&] { lookup.prepare_search("standard", params); }, "物品状态选项无效");
}

void unique_items_hide_mirrored_filter() {
    const auto item = read_trade_item("物品类别: 戒指\n稀有度: 传奇\n阿克莱的草原\n红玉戒指\n--------\n"
        "{ 传奇属性 }\n+38% 火焰抗性\n--------\n已复制\n已腐化");
    const auto draft = trade_draft_state(item, "1");
    const auto& statuses = draft.at("statusFilters");
    expect(statuses.size() == 4 &&
        std::ranges::none_of(statuses, [](const auto& filter) { return text(filter, "id") == "mirrored"; }),
        "a unique item advertised the mirrored filter");
    Json params{{"rarity", "any"}, {"stats", Json::array()}, {"statusFilters", {"mirrored", "corrupted"}}};
    const auto search = prepare_trade_search(item, "standard", params);
    expect(!search.status_filters.contains(ItemStatus::mirrored) && search.status_filters.at(ItemStatus::corrupted),
        "changing the rarity unlocked the mirrored filter for a unique item");
    params["rarity"] = "unique";
    const auto unique_search = prepare_trade_search(read_trade_item(rare_clipboard), "standard", params);
    expect(unique_search.status_filters == search.status_filters, "a unique search retained a mirrored filter");
}

void unidentified_item_status() {
    const auto item = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n齿轮戒指\n--------\n未鉴定（3阶）\n分裂");
    const auto draft = trade_draft_state(item, "1");
    expect(draft.at("modifiers").empty() && draft.at("rarity") == "rare" &&
        draft.at("statusFilters")[3].at("selected") == true && draft.at("statusFilters")[4].at("selected") == true,
        "unidentified equipment lost its grade or status flags");
    const auto search = prepare_trade_search(item, "standard", {{"rarity", "rare"}, {"stats", Json::array()},
        {"statusFilters", {"identified"}}});
    expect(search.rarity == "rare" && !search.status_filters.at(ItemStatus::unidentified),
        "hidden affixes changed the grade or prevented an identification filter");
}

void unidentified_unique_lookup_by_base() {
    constexpr std::pair<std::string_view, std::string_view> items[]{
        {"物品类别: 珠宝\r\n稀 有 度: 传奇\r\n翠绿珠宝\r\n--------\r\n物品等级: 83\r\n--------\r\n未鉴定\r\n--------\r\n"
         "放置到一个天赋树的珠宝插槽中以产生效果。右键点击以移出插槽。\r\n--------\r\n出售获得通货:非绑定", "翠绿珠宝"},
        {"物品类别: 胸甲\n稀有度: 传奇\n精良的 暮光法衣\n--------\n品质: +20%\n--------\n未鉴定", "暮光法衣"},
    };
    const auto with_implicit = read_trade_item("物品类别: 珠宝\n稀有度: 传奇\n翠绿珠宝\n--------\n未鉴定\n--------\n"
        "全域暴击伤害加成 +10% (implicit)");
    expect(with_implicit.modifiers.size() == 1 && with_implicit.modifiers.front().effects.front().category == "implicit",
        "ignoring unidentified item instructions hid a visible implicit");
    MarketFixture fixture;
    for (const auto& [clipboard, base] : items) {
        const auto item = read_trade_item(clipboard);
        expect(!item.unique_name && item.rarity == "unique" && item.statuses.contains(ItemStatus::unidentified) &&
            item.modifiers.empty(), "an unidentified unique gained a name or modifiers");
        for (const bool checked : {true, false}) {
            Json params{{"rarity", "normal"}, {"stats", Json::array()},
                {"statusFilters", checked ? Json::array({"identified"}) : Json::array()}};
            fixture.market.search(prepare_trade_search(item, "standard", params), "verified_session", {});
            const auto& query = fixture.query.at("query");
            const auto& filters = query.at("filters");
            expect(query.at("type") == base && !query.contains("name") && !query.contains("term") &&
                filters["type_filters"]["filters"]["rarity"]["option"] == "unique" &&
                filters["misc_filters"]["filters"]["identified"]["option"] == (checked ? "false" : "true"),
                "an unnamed unique lost its exact base, locked rarity or requested identification status");
        }
    }
}

void unidentified_unique_name_choices() {
    constexpr auto clipboard = "物品类别: 珠宝\n稀有度: 传奇\n翠绿珠宝\n--------\n未鉴定";
    const auto copy = [clipboard](auto) { return clipboard; };
    MarketFixture fixture;
    TradeLookup lookup(fixture.request);
    lookup.capture(copy);
    const auto draft = finish(lookup).back().state;
    const auto& choices = draft.at("uniqueNames");
    expect(choices.at("baseType") == "翠绿珠宝" && choices.at("options").size() == 2 &&
        choices.at("options")[0].at("label") == "先祖的远视 翠绿珠宝", "the popup lost the matching official choices");
    Json params{{"draftId", draft.at("id")}, {"uniqueName", "先祖的远视 翠绿珠宝"},
        {"stats", Json::array()}, {"statusFilters", Json::array({"identified"})}};
    fixture.market.search(lookup.prepare_search("standard", params), "verified_session", {});
    expect(fixture.query["query"]["name"] == "先祖的远视" && fixture.query["query"]["type"] == "翠绿珠宝" &&
        fixture.query["query"]["filters"]["misc_filters"]["filters"]["identified"]["option"] == "false",
        "an exact selection lost the base, the unique name or the identification filter");
    params["uniqueName"] = "先祖的远视 翠绿珠宝（遗产）";
    fixture.market.search(lookup.prepare_search("standard", params), "verified_session", {});
    expect(fixture.query["query"]["name"]["discriminator"] == "legacy" &&
        fixture.query["query"]["type"]["discriminator"] == "legacy", "the official variant was not retained");
    params["uniqueName"] = "幻梦披风 暮光法衣";
    expect_error([&] { lookup.prepare_search("standard", params); }, "请选择同底材的传奇名称");
    params["uniqueName"] = "";
    fixture.market.search(lookup.prepare_search("standard", params), "verified_session", {});
    expect(!fixture.query["query"].contains("name") && fixture.query["query"]["type"] == "翠绿珠宝",
        "clearing the input did not restore a base-only search");

    lookup.capture(copy);
    expect(finish(lookup).back().state.at("uniqueNames") == choices &&
        std::ranges::count(fixture.paths, "/api/trade/data/items") == 1, "capturing another item refetched or lost the catalog");
}

void map_modifiers_initially_unselected() {
    constexpr std::string_view maps[]{
        "物品类别: 地图\n稀有度: 稀有\n诅咒之地\n海滨山丘\n--------\n地图阶级: 16\n--------\n"
        "{ 后缀属性 }\n+38(36-41)% 火焰抗性",
        "Item Class: Maps\nRarity: Rare\nDoom Reach\nStrand Map\n--------\nMap Tier: 16\n--------\n"
        "{ 后缀属性 }\n+38(36-41)% 火焰抗性",
    };
    MarketFixture fixture;
    TradeStatCatalog catalog(fixture.request);
    for (const auto item : maps) {
        auto draft = read_trade_item(item);
        catalog.resolve(draft, {});
        const auto state = trade_draft_state(draft, "1");
        const auto& rows = state.at("modifiers");
        expect(state.at("modifierMode") == "unselected" && rows.size() == 1 &&
            rows[0].at("filterable") == true && rows[0].at("defaultMin") == 38,
            "map modifiers were hidden, preselected, or prevented from being selected");
        expect(prepare_trade_search(draft, "standard", {{"rarity", "rare"}, {"stats", Json::array()}}).stats.empty(),
            "an unselected map modifier became a mandatory filter");
        const auto custom = prepare_trade_search(draft, "standard", {{"rarity", "rare"},
            {"stats", Json::array({{{"rowId", 0}, {"min", 38}}})}});
        expect(custom.stats.size() == 1 && custom.stats[0].min == 38, "selected map modifier was ignored");
    }
}

void clipboard_modifier_parsing() {
    const auto ring = read_trade_item(rare_clipboard);
    const auto& ring_modifiers = ring.modifiers;
    expect(ring.item == "齿轮戒指" && ring.rarity == "rare" && ring_modifiers.size() == 9,
        "clipboard parser lost ring modifiers or included item metadata");
    expect(std::ranges::equal(ring_modifiers, std::initializer_list<std::string_view>{
        "允许的前缀 -1", "允许的后缀 +1", "基底词缀不能改变", "后缀幅度提高 25%",
        "攻击附加 7(3-7) - 72(68-72) 基础闪电伤害", "+27(27-31) 最大能量护盾", "+38(36-41)% 火焰抗性",
        "每秒再生 34.1(32.1-48) 生命", "每击败一名敌人获得61(56-72)点生命"},
        std::ranges::equal_to{}, &TradeModifier::text), "clipboard parser changed a ring modifier's original text");
    expect(ring_modifiers[0].effects.front().category == "implicit" && !ring_modifiers[0].effects.front().has_roll_range &&
        ring_modifiers[2].text() == "基底词缀不能改变" && ring_modifiers[2].effects.front().bounds_locked,
        "clipboard parser lost the base modifier source or fixed value marker");
    expect(ring_modifiers[4].affix_kind == AffixKind::prefix && ring_modifiers[4].effects.front().has_roll_range &&
        ring_modifiers[6].affix_kind == AffixKind::suffix && ring_modifiers[6].effects.front().has_roll_range,
        "clipboard parser depended on the trade catalog to recognize roll ranges");
}

void synthesised_belt_modifier_parsing() {
    const auto belt = read_trade_item("物品类别: 腰带\n稀 有 度: 稀有\n责难 束灵\n忆境 扣链腰带\n--------\n"
        "需求:\n等级: 67\n--------\n物品等级: 85\n--------\n"
        "{ 基底属性 — 属性 }\n敏捷提高 15(13-15)%\n--------\n"
        "{ 前缀属性 \"衰退的\" (等阶：1) — 生命 }\n药剂生命回复速度加快 35(35-40)%\n"
        "{ 前缀属性 \"纯蓝的\" (等阶：1) — 魔力 }\n+65(65-68) 最大魔力\n"
        "{ 后缀属性 \"提耶须之\" (等阶：1) — 元素, 火焰, 抗性 }\n+47(46-48)% 火焰抗性\n"
        "{ 后缀属性 \"海豹之\" (等阶：7) — 元素, 冰霜, 抗性 }\n+13(12-17)% 冰霜抗性\n"
        "{ 后缀属性 \"啜饮之\" (等阶：1) }\n药剂充能使用降低 14(20-10)%\n--------\n"
        "忆境物品\n--------\n出售获得通货:非绑定");
    const auto state = trade_draft_state(belt, "1");
    const auto& rows = state.at("modifiers");
    constexpr std::pair<std::string_view, std::string_view> expected[]{
        {"base", "敏捷提高 15(13-15)%"},
        {"prefix", "药剂生命回复速度加快 35(35-40)%"},
        {"prefix", "+65(65-68) 最大魔力"},
        {"suffix", "+47(46-48)% 火焰抗性"},
        {"suffix", "+13(12-17)% 冰霜抗性"},
        {"suffix", "药剂充能使用降低 14(20-10)%"},
    };
    expect(belt.item == "扣链腰带" && belt.statuses.contains(ItemStatus::synthesised) && rows.size() == std::size(expected),
        "belt parser included an item status or missed an effect");
    for (std::size_t i = 0; i < std::size(expected); ++i) {
        const auto& [section, effect] = expected[i];
        expect(rows[i].at("section") == section && rows[i].at("text") == effect && belt.modifiers[i].effects.front().has_roll_range,
            "belt parser changed a modifier's source, text or roll range");
    }
}

void unique_jewel_modifier_parsing() {
    const auto jewel = read_trade_item("物品类别: 珠宝\n稀 有 度: 传奇\n命运的拘束\n三相珠宝\n--------\n"
        "仅限: 1\n--------\n物品等级: 87\n--------\n"
        "{ 传奇属性 }\n若已装备 2 件裂界者物品，6 米范围内的敌人会被恐惧\n"
        "（恐惧的敌人受到的法术伤害提高 10%）\n(未装备药剂和珠宝)\n"
        "{ 传奇属性 — 施法, 暴击 }\n若装备 4 件塑界者物品，法术暴击几率 +1.37(1-1.5)%\n"
        "{ 传奇属性 }\n若装备 6 件督军物品，耐力球数量上限 +1\n--------\n"
        "那些追求者的激情和悲剧驱动着\n未来不断向前螺旋发展。\n--------\n"
        "放置到一个天赋树的珠宝插槽中以产生效果。右键点击以移出插槽。\n--------\n出售获得通货:非绑定");
    const auto& modifiers = jewel.modifiers;
    expect(jewel.item == "命运的拘束 三相珠宝" && std::ranges::equal(modifiers, std::initializer_list<std::string_view>{
        "若已装备 2 件裂界者物品，6 米范围内的敌人会被恐惧",
        "若装备 4 件塑界者物品，法术暴击几率 +1.37(1-1.5)%",
        "若装备 6 件督军物品，耐力球数量上限 +1"},
        std::ranges::equal_to{}, &TradeModifier::text), "jewel parser included non-affix text");
    expect(!modifiers[0].effects.front().has_roll_range && modifiers[1].effects.front().has_roll_range && !modifiers[2].effects.front().has_roll_range &&
        std::ranges::all_of(modifiers, [](const auto& modifier) { return modifier.effects.front().category == "explicit"; }),
        "jewel parser lost a unique mod's source or an inline roll range");
}

void item_descriptions() {
    const auto advanced = read_trade_item("物品类别: 短杖\n稀有度: 传奇\n苦梦〖仿品〗\n影语短杖\n--------\n"
        "物品等级: 85\n--------\n{ 基底属性 }\n元素伤害提高 22%\n--------\n{ 传奇属性 }\n"
        "“火球” 的效果提高 15%\n此物品上的技能石受到 15 级的元素穿透辅助\n--------\n"
        "“#第二千五百二十次实验：我在这东西上倾注的时间已经数不清了。\n这是上级给我的惩罚……”\n--------\n已腐化");
    expect(advanced.modifiers.size() == 2 && advanced.modifiers[1].text() ==
        "“火球” 的效果提高 15%\n此物品上的技能石受到 15 级的元素穿透辅助",
        "quoted flavour text was exposed as modifiers or genuine effects were removed");

    const auto basic = read_trade_item("Item Class: Rings\nRarity: Unique\nExample Ring\nRuby Ring\n--------\n"
        "Item Level: 85\n--------\n+20% to Fire Resistance (implicit)\n--------\n"
        "This item grants an undocumented skill\n--------\nA light once shone here.\nIts maker never returned.\n--------\n"
        "+10 to Strength (crafted)");
    expect(basic.modifiers.size() == 3 && basic.modifiers[1].text() == "This item grants an undocumented skill" &&
        basic.modifiers[2].effects.front().category == "crafted", "unquoted trailer replaced an actual modifier section");

    const auto named = read_trade_item("物品类别: 戒指\n稀有度: 稀有\n忧伤之眼\n红玉戒指\n--------\n"
        "物品描述：一段带标签的物品说明\n下一行说明\n--------\n+15% 火焰抗性\n"
        "‘效果’ 仍可查看\n--------\nDescription:\nAn English description");
    expect(named.modifiers.size() == 2 && named.modifiers[0].text() == "+15% 火焰抗性",
        "labelled descriptions were treated as modifier text");
}

void lookup_lifecycle() {
    MarketFixture fixture;
    TradeLookup lookup(fixture.request);
    const auto draft = capture_ring(lookup);
    auto params = fire_filter(draft);
    params["statusFilters"] = Json::array({"corrupted"});
    fixture.status = 401;
    lookup.search(lookup.prepare_search("standard", params), {"verified_session", 7});
    auto expired = finish(lookup).back();
    const auto* retry = expired.retry ? std::get_if<TradeSearch>(&*expired.retry) : nullptr;
    expect(expired.rejected_session == 7 && retry && retry->item == "齿轮戒指" &&
        retry->league == "standard", "expired lookup did not retain the item and league for retry");
    fixture.status = 200;
    const auto original_query = fixture.query;
    lookup.search(*expired.retry, {"verified_session", 8}, false);
    expect(!lookup.capturing() && finish(lookup).back().state.at("status") == "result" && fixture.query == original_query,
        "retry did not reuse the submitted item and filters without copying again");
    fixture.status = 401;
    lookup.search(*expired.retry, {"verified_session", 9}, false);
    const auto rejected_retry = finish(lookup).back();
    expect(rejected_retry.rejected_session == 9 && !rejected_retry.retry, "retry could request another recovery");
    const auto requests = fixture.paths.size();
    lookup.capture([](auto) { return std::string{}; });
    expect(finish(lookup).back().state.at("status") == "error" && fixture.paths.size() == requests, "empty copy triggered a network request");
    lookup.capture([](std::stop_token stop) {
        while (!stop.stop_requested()) std::this_thread::sleep_for(1ms);
        return rare_clipboard;
    });
    lookup.cancel();
    const auto cancelled = finish(lookup);
    expect(cancelled.empty() && fixture.paths.size() == requests,
        "cancelled lookup reported late results or queried the trade site");
}

}

int main() {
    try {
        market_searches();
        lookup_more_listings();
        compressed_search_id();
        market_failures();
        shortcut_settings();
        price_window_layout();
        preview_window_layout();
        check_trade_window();
        lookup_filters();
        fixed_and_duplicate_bounds();
        matching_stat_candidates();
        localized_unique_stat_matching();
        local_stat_matching();
        roll_range_visibility();
        multiline_affix_with_fixed_effect();
        reduced_stat_matching();
        catalog_failure();
        unsupported_trade_categories();
        no_modifier_rarity_defaults();
        unique_lookup_and_season_retry();
        item_status_filters();
        unique_items_hide_mirrored_filter();
        unidentified_item_status();
        unidentified_unique_lookup_by_base();
        unidentified_unique_name_choices();
        check_gem_lookup();
        map_modifiers_initially_unselected();
        clipboard_modifier_parsing();
        synthesised_belt_modifier_parsing();
        MarketFixture catalog;
        check_trade_names(catalog.request);
        check_trade_fractures(catalog.request);
        unique_jewel_modifier_parsing();
        item_descriptions();
        lookup_lifecycle();
        check_map_analysis();
        std::cout << "Trade query, shortcut settings and lookup lifecycle checks passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
