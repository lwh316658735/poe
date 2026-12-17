#include "trade_lookup.hpp"
#include "../map_analysis.hpp"
#include "../task_execution.hpp"

namespace poe {
namespace {

Json failure(std::string_view message, bool more = false) {
    return {{"status", more ? "moreError" : "error"}, {"message", message}};
}

}

TradeLookup::TradeLookup(TradeRequest request) : market_(request), catalog_(request), items_catalog_(std::move(request)) {}

void TradeLookup::capture(Capture copy, ItemLookupMode mode) {
    if (busy_) return;
    draft_.reset();
    ++draft_id_;
    start_worker([this, copy = std::move(copy), mode](std::stop_token stop) {
        const auto content = copy(stop);
        wait_for(stop, 0);
        if (mode == ItemLookupMode::trade) {
            resolve_trade_item(content, stop);
            return;
        }
        auto state = analyze_map_item(content);
        wait_for(stop, 0);
        publish({std::move(state), true, {}, {}, {}});
    }, true, mode);
}

void TradeLookup::resolve_trade_item(std::string_view content, std::stop_token stop) {
    auto draft = read_trade_item(content);
    if (draft.kind == TradeItemKind::unavailable) {
        publish({{}, true, {}, {}, {}});
        return;
    }
    const bool needs_items = draft.unique_names || draft.gem || draft.name_match == TradeNameMatch::needs_catalog;
    if (!draft.modifiers.empty() || needs_items) {
        publish({{{"status", "catalog"}, {"item", draft.item}, {"catalogNames", needs_items}}, false, {}, {}, {}});
    }
    catalog_.resolve(draft, stop);
    if (needs_items) items_catalog_.resolve(draft, stop);
    wait_for(stop, 0);
    publish({{}, true, {}, {}, std::move(draft)});
}

TradeSearch TradeLookup::prepare_search(std::string league, const Json& params) const {
    if (busy_) throw std::runtime_error("请等待当前查价操作完成。");
    if (!draft_ || text(params, "draftId") != std::to_string(draft_id_)) throw std::runtime_error("物品信息已失效，请重新读取物品。");
    return prepare_trade_search(*draft_, std::move(league), params);
}

void TradeLookup::search(TradeLookupRequest request, TradeSession session, bool can_recover) {
    start_worker([this, request = std::move(request), session = std::move(session), can_recover](std::stop_token stop) mutable {
        run_search(std::move(request), session, can_recover, stop);
    }, false);
}

void TradeLookup::start_worker(std::function<void(std::stop_token)> work, bool capturing, ItemLookupMode mode) {
    if (busy_) return;
    worker_ = std::jthread([this, work = std::move(work), mode](std::stop_token stop) {
        try { work(stop); }
        catch (const Cancelled&) { publish({{}, true, {}, {}, {}}); }
        catch (const std::exception& error) {
            auto state = failure(error.what());
            if (mode == ItemLookupMode::map_analysis) state["status"] = "mapAnalysisError";
            publish({std::move(state), true, {}, {}, {}});
        }
    });
    busy_ = true;
    capturing_ = capturing;
    discard_ = false;
    ui_update_.reset();
}

void TradeLookup::report(std::string_view message, bool more) {
    if (!busy_) ui_update_ = TradeLookupUpdate{failure(message, more), false, {}, {}, {}};
}

void TradeLookup::cancel() {
    draft_.reset();
    if (busy_) {
        discard_ = true;
        worker_.request_stop();
    }
    ui_update_.reset();
}

std::vector<TradeLookupUpdate> TradeLookup::take_updates() {
    std::vector<TradeLookupUpdate> updates;
    {
        const std::lock_guard lock(mutex_);
        updates.swap(updates_);
    }
    for (auto& update : updates) {
        capturing_ = false;
        if (update.complete) busy_ = false;
        if (update.draft && !discard_) {
            draft_ = std::move(*update.draft);
            update.draft.reset();
            update.state = trade_draft_state(*draft_, std::to_string(draft_id_));
        }
    }
    if (discard_) updates.clear();
    if (ui_update_) {
        updates.push_back(std::move(*ui_update_));
        ui_update_.reset();
    }
    return updates;
}

void TradeLookup::publish(TradeLookupUpdate update) {
    const std::lock_guard lock(mutex_);
    updates_.push_back(std::move(update));
}

void TradeLookup::run_search(TradeLookupRequest request, const TradeSession& session, bool can_recover, std::stop_token stop) {
    const auto* search = std::get_if<TradeSearch>(&request);
    try {
        wait_for(stop, 0);
        if (search) publish({{{"status", "searching"}, {"item", search->item}}, false, {}, {}, {}});
        auto result = search ? market_.search(*search, session.value, stop) : market_.more(session.value, stop);
        wait_for(stop, 0);
        result["status"] = "result";
        publish({std::move(result), true, {}, {}, {}});
    } catch (const TradeSessionExpired& error) {
        auto retry = can_recover ? std::optional{std::move(request)} : std::nullopt;
        publish({failure(error.what(), !search), true, session.revision, std::move(retry), {}});
    } catch (const std::exception& error) {
        publish({failure(error.what(), !search), true, {}, {}, {}});
    }
}

}
