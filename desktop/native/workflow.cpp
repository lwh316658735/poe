#include "workflow.hpp"
#include "items.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <set>
#include <stdexcept>

namespace poe {
namespace {

constexpr std::string_view detection = "item_detection";
constexpr std::string_view branch = "item_detection_branch_start";
constexpr std::array leaves{
    "delay", "mouse_move", "click", "keyboard", "reforge_item", "place_item",
    // Retired inventory types remain readable so their tasks can be converted and repaired.
    "backpack_position", "move_cell", "move_to_bag_index", "reference_task",
};
constexpr std::array rarities{"normal", "magic", "rare", "unique"};

std::string_view closing_type(std::string_view type) {
    if (type == "loop_start") return "loop_end";
    if (type == detection) return "item_detection_end";
    if (type == branch) return "item_detection_branch_end";
    return {};
}

void validate_detection(const Step& step) {
    std::set<std::string> assigned;
    bool in_branches = false;
    for (const auto& child : step.children) {
        if (child.type != branch) {
            if (in_branches) throw std::runtime_error("共用步骤必须位于稀有度分支之前");
            continue;
        }
        in_branches = true;
        const auto& values = member(child.params, "rarities");
        if (!values.is_array() || values.empty()) throw std::runtime_error("稀有度分支至少需要一种类型");
        for (const auto& rarity : values) {
            if (!rarity.is_string() || !valid_rarity(rarity.get_ref<const std::string&>()) ||
                !assigned.insert(rarity.get<std::string>()).second) {
                throw std::runtime_error("物品检测存在重复或无效的稀有度");
            }
        }
    }
    if (flag(step.params, "rarity_check_enabled") && assigned.empty()) {
        throw std::runtime_error("检查稀有度已开启，请配置至少一个分支");
    }
}

Step read_step(const Json& value, std::size_t number) {
    if (!value.is_object() || !member(value, "params").is_object()) {
        throw std::runtime_error("任务包含格式无效的步骤");
    }
    return {text(value, "type"), value.at("params"), flag(value, "enabled", true), number, {}};
}

std::vector<Step> parse_level(const Json& seq, std::size_t& index, std::string_view parent, unsigned depth) {
    if (depth > 64) throw std::runtime_error("任务步骤嵌套过深");
    std::vector<Step> result;
    while (index < seq.size()) {
        const auto position = index++;
        auto step = read_step(seq[position], position + 1);
        if (!parent.empty() && step.type == closing_type(parent)) return result;
        if (step.type == branch && parent != detection) {
            throw std::runtime_error("稀有度分支必须直接位于物品检测块内");
        }
        if (!closing_type(step.type).empty()) {
            step.children = parse_level(seq, index, step.type, depth + 1);
            if (step.type == detection) validate_detection(step);
        } else if (std::ranges::find(leaves, step.type) == leaves.end()) {
            throw std::runtime_error("未知步骤或未匹配的结束边界：" + step.type);
        }
        result.push_back(std::move(step));
    }
    if (!parent.empty()) throw std::runtime_error("步骤块缺少结束边界：" + std::string(parent));
    return result;
}

bool effective(const Step& step, bool ignore_delay) {
    if (!step.enabled) return false;
    if (step.type == "delay") return !ignore_delay;
    if (closing_type(step.type).empty()) return true;
    return std::ranges::any_of(step.children, [&](const Step& child) {
        if (step.type == detection && child.type == branch && !flag(step.params, "rarity_check_enabled")) return false;
        return effective(child, step.type == "loop_start");
    });
}

Flow run_loop(const Step& step, const Execution& actions) {
    const int count = integer(step.params, "loop_count", 1);
    const double pause = number(step.params, "interval");
    if (count < 0 || pause < 0) throw std::runtime_error("循环次数或间隔无效");
    for (int cycle = 0; count == 0 || cycle < count;) {
        actions.wait(0);
        const auto outcome = execute_steps(step.children, actions, true);
        if (outcome == Flow::break_loop) return Flow::proceed;
        if (outcome == Flow::stop || outcome == Flow::next_cycle) return outcome;
        if (count != 0) ++cycle;
        if (count == 0 || cycle < count) actions.wait(pause);
    }
    return Flow::proceed;
}

const Step* selected_branch(const Step& step, const ItemDetection& item) {
    if (!item.rarity) return nullptr;
    for (const auto& child : step.children) {
        if (child.type != branch || !child.enabled) continue;
        const auto& values = member(child.params, "rarities");
        if (std::ranges::find(values, Json(*item.rarity)) != values.end()) return &child;
    }
    return nullptr;
}

Flow run_detection(const Step& step, const Execution& actions, bool in_loop) {
    const bool check_rarity = flag(step.params, "rarity_check_enabled");
    const auto item = actions.detect({
        .rarity = check_rarity,
        .clear_clipboard_before_copy = flag(step.params, "clear_clipboard_before_copy"),
    });
    if (!item.present) return Flow::proceed;
    const Step* selected = check_rarity ? selected_branch(step, item) : nullptr;
    if (check_rarity && selected == nullptr) {
        actions.log("稀有度未匹配，跳过物品检测块");
        return Flow::proceed;
    }
    const auto common = execute_steps(step.children, actions, in_loop);
    if (common != Flow::proceed || selected == nullptr) return common;
    actions.log("命中稀有度分支 " + *item.rarity);
    return execute_steps(selected->children, actions, in_loop);
}

std::string_view trim(std::string_view line) {
    constexpr std::string_view space = " \t\r\n";
    const auto first = line.find_first_not_of(space);
    if (first == std::string_view::npos) return {};
    return line.substr(first, line.find_last_not_of(space) - first + 1);
}

std::optional<std::string> rarity_name(std::string_view value) {
    if (value == "普通" || value == "Normal") return "normal";
    if (value == "魔法" || value == "Magic") return "magic";
    if (value == "稀有" || value == "Rare") return "rare";
    if (value == "传奇" || value == "傳奇" || value == "Unique") return "unique";
    return std::nullopt;
}

}

const Json& member(const Json& object, std::string_view key) {
    static const Json missing;
    if (!object.is_object()) return missing;
    const auto it = object.find(std::string(key));
    return it == object.end() ? missing : *it;
}

std::string text(const Json& object, std::string_view key, std::string fallback) {
    const auto& value = member(object, key);
    return value.is_string() ? value.get<std::string>() : std::move(fallback);
}

bool flag(const Json& object, std::string_view key, bool fallback) {
    const auto& value = member(object, key);
    return value.is_boolean() ? value.get<bool>() : fallback;
}

int integer(const Json& object, std::string_view key, int fallback) {
    const double value = number(object, key, fallback);
    if (value < std::numeric_limits<int>::min() || value > std::numeric_limits<int>::max()) {
        throw std::runtime_error("参数超出范围：" + std::string(key));
    }
    return static_cast<int>(value);
}

double number(const Json& object, std::string_view key, double fallback) {
    const auto& value = member(object, key);
    double parsed = fallback;
    if (value.is_number()) {
        parsed = value.get<double>();
    } else if (value.is_string()) {
        const auto& raw = value.get_ref<const std::string&>();
        std::size_t consumed = 0;
        try {
            parsed = std::stod(raw, &consumed);
        } catch (const std::invalid_argument&) {
            return fallback;
        }
        if (consumed != raw.size()) return fallback;
    }
    if (!std::isfinite(parsed)) throw std::runtime_error("参数无效：" + std::string(key));
    return parsed;
}

Json migrate_steps(const Json& legacy) {
    if (!legacy.is_array()) throw std::runtime_error("执行步骤必须为列表");
    Json result = Json::array();
    bool renumber = false;
    for (auto step : legacy) {
        if (step.is_object() && !step.contains("params")) step["params"] = Json::object();
        const auto& params = member(step, "params");
        const bool old_detection = text(step, "type") == detection && params.is_object() &&
            integer(params, "item_detection_block_version") < 1;
        if (old_detection) step["params"]["item_detection_block_version"] = 1;
        result.push_back(step);
        if (!old_detection) continue;
        result.push_back({
            {"type", "item_detection_end"}, {"params", Json::object()},
            {"description", "结束物品检测"}, {"enabled", flag(step, "enabled", true)},
        });
        renumber = true;
    }
    if (renumber) {
        for (std::size_t i = 0; i < result.size(); ++i) result[i]["step"] = i + 1;
    }
    return result;
}

std::vector<Step> compile_steps(const Json& sequence) {
    auto upgraded = migrate_steps(sequence);
    std::size_t index = 0;
    return parse_level(upgraded, index, {}, 0);
}

Flow execute_steps(const std::vector<Step>& steps, const Execution& actions, bool in_loop) {
    for (const auto& step : steps) {
        actions.wait(0);
        if (step.type == branch || !effective(step, false)) continue;
        Flow outcome = Flow::proceed;
        if (step.type == "loop_start") outcome = run_loop(step, actions);
        else if (step.type == detection) outcome = run_detection(step, actions, in_loop);
        else outcome = actions.perform(step, in_loop);
        if (outcome != Flow::proceed) return outcome;
    }
    return Flow::proceed;
}

bool matches_clipboard_text(std::string_view clipboard, std::string_view match_text, int min_matches) {
    if (clipboard.empty()) return false;
    int matches = 0;
    while (!match_text.empty()) {
        const auto end = match_text.find_first_of("\r\n");
        const auto line = trim(match_text.substr(0, end));
        if (!line.empty() && clipboard.find(line) != std::string_view::npos && ++matches == min_matches) return true;
        if (end == std::string_view::npos) break;
        match_text.remove_prefix(end + 1);
    }
    return false;
}

ItemDetection parse_item_detection(std::string_view clipboard, ItemDetectionChecks checks) {
    if (clipboard.starts_with("\xef\xbb\xbf")) clipboard.remove_prefix(3);
    if (trim(clipboard).empty()) return {};
    ItemDetection result{true, (checks.rarity || checks.affix_count) ? item_rarity(clipboard) : std::nullopt};
    if (checks.affix_count && (result.rarity == "magic" || result.rarity == "rare")) result.affix_counts.emplace();
    if (!checks.unidentified && !checks.corruption && !result.affix_counts) return result;

    while (!clipboard.empty()) {
        const auto end = clipboard.find('\n');
        const auto line = trim(clipboard.substr(0, end));
        const auto status = checks.unidentified || checks.corruption ? item_status_line(line) : std::nullopt;
        if (checks.unidentified && status == ItemStatus::unidentified) result.unidentified = true;
        if (checks.corruption && (status == ItemStatus::corrupted || status == ItemStatus::twice_corrupted)) result.corrupted = true;
        if (result.affix_counts) {
            const auto kind = affix_header_kind(line);
            if (kind == AffixKind::prefix) ++result.affix_counts->prefix;
            if (kind == AffixKind::suffix) ++result.affix_counts->suffix;
        }
        if (end == std::string_view::npos ||
            (!result.affix_counts && (!checks.unidentified || result.unidentified) && (!checks.corruption || result.corrupted))) break;
        clipboard.remove_prefix(end + 1);
    }
    return result;
}

std::optional<std::string_view> item_rarity_field(std::string_view line) {
    const auto separator = line.find(':');
    const auto wide_separator = line.find("：");
    const auto split = std::min(separator, wide_separator);
    if (split == std::string_view::npos) return std::nullopt;
    auto header = std::string(trim(line.substr(0, split)));
    std::erase_if(header, [](char ch) { return ch == ' ' || ch == '\t'; });
    if (header != "稀有度" && header != "Rarity" && header != "rarity") return std::nullopt;
    return trim(line.substr(split + (split == wide_separator ? std::string_view("：").size() : 1)));
}

std::optional<std::string> item_rarity(std::string_view clipboard) {
    if (clipboard.starts_with("\xef\xbb\xbf")) clipboard.remove_prefix(3);
    while (!clipboard.empty()) {
        const auto end = clipboard.find('\n');
        const auto line = trim(clipboard.substr(0, end));
        if (line.starts_with("--------")) break;
        if (const auto field = item_rarity_field(line)) {
            if (auto rarity = rarity_name(*field)) return rarity;
        }
        if (end == std::string_view::npos) break;
        clipboard.remove_prefix(end + 1);
    }
    return std::nullopt;
}

bool valid_rarity(std::string_view value) {
    return std::ranges::find(rarities, value) != rarities.end();
}

}
