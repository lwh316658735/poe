#include "flow_graph.hpp"
#include "flow_ports.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace poe {
namespace {

using NodeIndex = std::map<std::string, std::size_t, std::less<>>;

[[noreturn]] void invalid(std::string message) {
    throw std::runtime_error("流程图：" + std::move(message));
}

const Json& ports() {
    static const auto definitions = Json::parse(flow_ports_json);
    return definitions;
}

bool includes(const Json& values, const std::string& port) {
    return values.is_array() && std::ranges::find(values, Json(port)) != values.end();
}

const Json& affix_count_ports() { return ports().at("item_detection").at("affix_count"); }

bool detection_port_active(const Json& params, bool enabled, const std::string& port) {
    if (port == "miss") return true;
    if (!enabled || flag(params, "legacy_empty")) return false;
    if (port == "corrupted") return flag(params, "corruption_check_enabled");
    if (port == "unidentified") return flag(params, "unidentified_check_enabled");
    const bool check_affixes = flag(params, "affix_count_check_enabled");
    if (port == "found") return !check_affixes && !flag(params, "rarity_check_enabled");
    if (valid_rarity(port)) return !check_affixes && flag(params, "rarity_check_enabled");
    return check_affixes || !includes(affix_count_ports(), port);
}

bool execution_port_active(const Step& step, const std::string& port) {
    return step.type != "item_detection" || detection_port_active(step.params, step.enabled, port);
}

std::set<std::string> reachable_graph_nodes(const Json& graph) {
    std::string start;
    std::map<std::string, const Json*> detections;
    for (const auto& node : member(graph, "nodes")) {
        const auto& step = member(node, "step");
        const auto type = text(step, "type");
        if (type == "start" && start.empty()) start = text(node, "id");
        if (type == "item_detection") detections.emplace(text(node, "id"), &step);
    }
    if (start.empty()) return {};

    std::map<std::string, std::vector<std::string>> exits;
    for (const auto& edge : member(graph, "edges")) {
        const auto from = text(edge, "from");
        const auto detection = detections.find(from);
        if (detection != detections.end()) {
            const auto& step = *detection->second;
            if (!detection_port_active(member(step, "params"), flag(step, "enabled", true), text(edge, "port"))) continue;
        }
        exits[from].push_back(text(edge, "to"));
    }
    std::set<std::string> seen{start};
    std::vector<std::string> pending{start};
    for (std::size_t i = 0; i < pending.size(); ++i) {
        const auto routes = exits.find(pending[i]);
        if (routes == exits.end()) continue;
        for (const auto& to : routes->second) {
            if (seen.insert(to).second) pending.push_back(to);
        }
    }
    return seen;
}

bool valid_position(const Json& position) {
    return position.is_number() && std::isfinite(position.get<double>());
}

std::size_t node_index(const NodeIndex& index, const std::string& id) {
    const auto found = index.find(id);
    if (found == index.end()) invalid("找不到节点 " + id);
    return found->second;
}

void validate_move_integer(const Json& params, std::string_view name, int minimum, const std::string& id) {
    if (!params.contains(name)) return;
    const auto& value = member(params, name);
    if (!value.is_number_integer() || value.get<double>() < minimum ||
        value.get<double>() > std::numeric_limits<int>::max()) {
        invalid("背包移动参数超出整数范围（" + id + "）");
    }
}

void validate_inventory_move(std::string_view type, const Json& params, const std::string& id) {
    if (type == "move_to_inventory_start") {
        if (params.contains("condition_enabled") && !params.at("condition_enabled").is_boolean()) {
            invalid("起始位置的轮次开关无效（" + id + "）");
        }
        if (!flag(params, "condition_enabled", true)) return;
        const auto comparison = text(params, "comparison", "=");
        if ((params.contains("comparison") && !params.at("comparison").is_string()) ||
            (comparison != "=" && comparison != ">=" && comparison != "<=" && comparison != "!=")) {
            invalid("起始位置的轮次判断无效（" + id + "）");
        }
        validate_move_integer(params, "round", 1, id);
    } else if (type == "move_inventory_cells") {
        validate_move_integer(params, "dx_cells", std::numeric_limits<int>::min(), id);
        validate_move_integer(params, "dy_cells", std::numeric_limits<int>::min(), id);
    }
}

NodeIndex read_nodes(const Json& rows, FlowGraph& result) {
    if (!rows.is_array() || rows.empty()) invalid("缺少节点");
    NodeIndex index;
    bool has_start = false;
    for (const auto& row : rows) {
        const auto id = text(row, "id");
        const auto& definition = member(row, "step");
        const auto type = text(definition, "type");
        const auto& params = member(definition, "params");
        const auto position = result.nodes.size();
        if (id.empty() || !index.emplace(id, position).second) invalid("节点 ID 缺失或重复");
        if (!ports().contains(type) || !params.is_object() || !valid_position(member(row, "x")) ||
            !valid_position(member(row, "y"))) invalid("节点格式无效（" + id + "）");
        if (type == "start") {
            if (has_start) invalid("只能有一个开始节点");
            result.entry = position;
            has_start = true;
        }
        result.nodes.push_back({id, {type, params, flag(definition, "enabled", true), position + 1, {}}, {}, {}, {}, {}});
    }
    if (!has_start) invalid("缺少开始节点");
    return index;
}

double edge_delay(const Json& row, const std::string& source) {
    if (!row.contains("delay_ms")) return 0;
    const auto& value = row.at("delay_ms");
    const auto duration = value.is_number() ? value.get<double>() : 0;
    if (!std::isfinite(duration) || duration <= 0 || duration > std::numeric_limits<int>::max()) {
        invalid("连线延迟超出范围（" + source + "）");
    }
    return duration / 1000.0;
}

void read_edges(const Json& rows, const NodeIndex& index, const std::set<std::string>& reachable, FlowGraph& result) {
    if (!rows.is_array()) invalid("连线必须为列表");
    std::set<std::pair<std::size_t, std::string>> used_ports;
    for (const auto& row : rows) {
        const auto from = node_index(index, text(row, "from"));
        const auto to = node_index(index, text(row, "to"));
        const auto port = text(row, "port");
        auto& source = result.nodes[from];
        const auto& definition = ports().at(source.step.type);
        if (to == result.entry || (!includes(definition.at("required"), port) &&
            !includes(member(definition, "optional"), port) && !includes(member(definition, "affix_count"), port))) {
            invalid("连线端口无效（" + source.id + "）");
        }
        if (!used_ports.emplace(from, port).second) {
            invalid("同一出口只能连接一个目标（" + source.id + "）");
        }
        if (!execution_port_active(source.step, port)) continue;
        const auto delay = reachable.contains(source.id) ? edge_delay(row, source.id) : 0;
        source.outputs.emplace(port, FlowTransition{to, delay});
    }
}

void validate_inventory_start_exits(const FlowNode& node) {
    const bool common = node.outputs.contains("next");
    const bool hit = node.outputs.contains("hit");
    const bool miss = node.outputs.contains("miss");
    if (common && (hit || miss)) {
        invalid("「忽略命中」和「命中／未命中」只能选一种接法（" + node.id + "）");
    }
    if (common) return;
    if (!flag(node.step.params, "condition_enabled", true)) {
        invalid("关闭轮次判断后请使用「下一步」出口（" + node.id + "）");
    }
    if (!hit || !miss) {
        invalid("请连接「命中」和「未命中」出口，或连接共用的「忽略命中」出口（" + node.id + "）");
    }
}

void validate_use_item(FlowNode& node, const FlowGraph& graph) {
    const auto& params = node.step.params;
    if (text(params, "item_name").find_first_not_of(" \t\r\n\f\v") == std::string::npos) {
        invalid("请选择要使用的物品（" + node.id + "）");
    }
    const auto& interval = member(params, "interval_ms");
    const auto duration = interval.is_number_integer() ? interval.get<double>() : -1;
    if (duration < 0 || duration > std::numeric_limits<int>::max()) {
        invalid("使用物品的步骤间隔必须是有效的非负整数毫秒（" + node.id + "）");
    }
    if (params.contains("continuous_use_enabled") && !params.at("continuous_use_enabled").is_boolean()) {
        invalid("使用物品的连用模式开关无效（" + node.id + "）");
    }
    if (!flag(params, "continuous_use_enabled")) return;
    const auto next = node.outputs.find("next");
    if (next == node.outputs.end()) invalid("连用模式的「下一步」需要连接到已启用的洗练条件（" + node.id + "）");
    const auto& check = graph.nodes[next->second.to];
    if (check.step.type != "reforge_item" || !check.step.enabled) {
        invalid("连用模式的「下一步」需要连接到已启用的洗练条件（" + node.id + "）");
    }
    const auto miss = check.outputs.find("miss");
    if (miss == check.outputs.end() || graph.nodes[miss->second.to].id != node.id) {
        invalid("洗练条件的「未命中」需要连回同一个使用物品节点（" + check.id + "）");
    }
    const auto match = check.outputs.find("match");
    if (match == check.outputs.end() || match->second.to == next->second.to || graph.nodes[match->second.to].id == node.id) {
        invalid("洗练条件的「匹配」需要连到连用回路之外（" + check.id + "）");
    }
    node.continuous_check = next->second.to;
}

AffixCountCheck read_affix_count_check(const Json& params, const std::string& id) {
    const auto mode = text(params, "affix_count_mode", "all");
    if ((params.contains("affix_count_mode") && !params.at("affix_count_mode").is_string()) ||
        (mode != "all" && mode != "any")) invalid("词缀数量的组合方式无效（" + id + "）");
    AffixCountCheck result{mode == "any", {}};
    const auto& conditions = member(params, "affix_count_conditions");
    if (!conditions.is_object()) invalid("请至少启用一项词缀数量条件（" + id + "）");
    constexpr std::array metrics{
        std::pair{"prefix", AffixCountMetric::prefix}, std::pair{"suffix", AffixCountMetric::suffix},
        std::pair{"total", AffixCountMetric::total},
    };
    for (const auto& [key, metric] : metrics) {
        if (!conditions.contains(key)) continue;
        const auto& rule = conditions.at(key);
        if (!rule.is_object() || !member(rule, "enabled").is_boolean()) invalid("词缀数量条件无效（" + id + "）");
        if (!flag(rule, "enabled")) continue;
        auto op = text(rule, "op");
        const auto& count = member(rule, "count");
        const auto value = count.is_number() ? count.get<double>() : -1;
        if ((op != "==" && op != ">=" && op != "<=" && op != "!=") || !std::isfinite(value) ||
            value < 0 || value > std::numeric_limits<int>::max() || std::trunc(value) != value) {
            invalid("词缀数量条件需要有效的比较符和非负整数（" + id + "）");
        }
        result.rules.push_back({metric, std::move(op), static_cast<int>(value)});
    }
    if (result.rules.empty()) invalid("请至少启用一项词缀数量条件（" + id + "）");
    return result;
}

void validate_item_detection(FlowNode& node) {
    const auto& params = node.step.params;
    if (!node.step.enabled || flag(params, "legacy_empty")) return;
    if (params.contains("affix_count_check_enabled") && !params.at("affix_count_check_enabled").is_boolean()) {
        invalid("词缀数量检查开关无效（" + node.id + "）");
    }
    if (!flag(params, "affix_count_check_enabled")) return;
    node.affix_count_check = read_affix_count_check(params, node.id);
    for (const auto& port : affix_count_ports()) {
        if (!node.outputs.contains(port.get_ref<const std::string&>())) {
            invalid("请连接词缀数量命中、词缀数量未命中和跳过词缀检查三个出口（" + node.id + "）");
        }
    }
}

void validate_text_detection(const Json& params, const std::string& id) {
    if (params.contains("match_text") && !params.at("match_text").is_string()) {
        invalid("文本检测的匹配文本格式无效（" + id + "）");
    }
    if (!params.contains("min_matches")) return;
    const auto& count = params.at("min_matches");
    const auto value = count.is_number() ? count.get<double>() : 0;
    if (value < 1 || value > std::numeric_limits<int>::max() || std::trunc(value) != value) {
        invalid("文本检测的最少命中条数须为正整数（" + id + "）");
    }
}

void validate_controls(const NodeIndex& index, const std::set<std::string>& reachable, bool legacy, FlowGraph& result) {
    for (auto& node : result.nodes) {
        if (!reachable.contains(node.id)) continue;
        const auto& step = node.step;
        if (!legacy && step.type == "delay") invalid("请在连线上设置延迟（" + node.id + "）");
        if (step.type == "loop_start" && (integer(step.params, "loop_count", 1) < 0 || number(step.params, "interval") < 0)) {
            invalid("循环次数或间隔无效（" + node.id + "）");
        }
        validate_inventory_move(step.type, step.params, node.id);
        if (step.type == "move_to_inventory_start") validate_inventory_start_exits(node);
        if (step.type == "use_item" && step.enabled) validate_use_item(node, result);
        if (step.type == "item_detection") validate_item_detection(node);
        if (step.type == "text_detection") validate_text_detection(step.params, node.id);
        for (const auto& port : ports().at(step.type).at("required")) {
            const auto& name = port.get_ref<const std::string&>();
            if (execution_port_active(step, name) && !node.outputs.contains(name)) invalid("存在未连接的出口（" + node.id + "）");
        }
        if (step.type != "loop_break") continue;
        const auto reference = text(step.params, "loop_id");
        const auto linked = index.find(reference);
        if (linked == index.end() || result.nodes[linked->second].step.type != "loop_start") {
            invalid("退出循环需要选择循环节点（" + node.id + "）");
        }
        node.linked_control = linked->second;
    }
}

std::vector<std::size_t> finish_order(const FlowGraph& graph) {
    std::vector<bool> seen(graph.nodes.size());
    std::vector<std::size_t> order;
    std::vector<std::pair<std::size_t, bool>> pending{{graph.entry, false}};
    while (!pending.empty()) {
        const auto [index, finished] = pending.back();
        pending.pop_back();
        if (finished) {
            order.push_back(index);
            continue;
        }
        if (seen[index]) continue;
        seen[index] = true;
        pending.emplace_back(index, true);
        for (const auto& [_, route] : graph.nodes[index].outputs) {
            if (!seen[route.to]) pending.emplace_back(route.to, false);
        }
    }
    return order;
}

bool mark_cycle_regions(FlowGraph& graph) {
    // Strongly connected components give mutually reachable cycles a shared budget.
    const auto order = finish_order(graph);
    std::vector<std::vector<std::size_t>> incoming(graph.nodes.size());
    for (const auto index : order) {
        for (const auto& [_, route] : graph.nodes[index].outputs) incoming[route.to].push_back(index);
    }
    std::vector<bool> assigned(graph.nodes.size());
    std::vector<std::size_t> region;
    bool has_cycle = false;
    for (auto it = order.rbegin(); it != order.rend(); ++it) {
        const auto root = *it;
        if (assigned[root]) continue;
        assigned[root] = true;
        region.assign(1, root);
        for (std::size_t i = 0; i < region.size(); ++i) {
            for (const auto predecessor : incoming[region[i]]) {
                if (assigned[predecessor]) continue;
                assigned[predecessor] = true;
                region.push_back(predecessor);
            }
        }
        const bool self_loop = std::ranges::any_of(graph.nodes[root].outputs,
            [root](const auto& exit) { return exit.second.to == root; });
        if (region.size() == 1 && !self_loop) continue;
        for (const auto index : region) graph.nodes[index].cycle_region = root;
        has_cycle = true;
    }
    return has_cycle;
}

std::size_t read_cycle_limit(const Json& limit) {
    if (!limit.is_number_integer() || limit <= 0 || limit > std::numeric_limits<int>::max()) {
        invalid("含回路的流程必须填写正整数回路次数上限");
    }
    return limit.get<std::size_t>();
}

class CycleBudget {
public:
    explicit CycleBudget(const FlowGraph& graph)
        : limit_(graph.cycle_limit.value_or(0)), positions_(limit_ ? graph.nodes.size() : 0, absent) {}

    void arrive(std::size_t index, const FlowNode& node, std::uint64_t task_round) {
        if (region_ != node.cycle_region) {
            region_ = node.cycle_region;
            completed_ = 0;
            trim_path(0);
        }
        if (!region_) return;
        const auto previous = positions_[index];
        if (previous == absent) {
            positions_[index] = path_.size();
            path_.push_back(index);
            return;
        }
        if (completed_ == limit_) {
            throw std::runtime_error("流程图达到回路保护上限（第 " + std::to_string(task_round) +
                " 轮，已完成 " + std::to_string(completed_) + " 次回路，回连目标为第 " +
                std::to_string(node.step.number) + " 个节点）");
        }
        ++completed_;
        // Remove the closed circuit so its internal nodes can form a new circuit.
        trim_path(previous + 1);
    }

private:
    void trim_path(std::size_t length) {
        while (path_.size() > length) {
            positions_[path_.back()] = absent;
            path_.pop_back();
        }
    }

    static constexpr auto absent = std::numeric_limits<std::size_t>::max();
    std::size_t limit_;
    std::vector<std::size_t> positions_;
    std::vector<std::size_t> path_;
    std::optional<std::size_t> region_;
    std::size_t completed_ = 0;
};

std::string_view rarity_port(const FlowNode& node, const ItemDetection& item) {
    if (item.rarity) {
        const auto matching = node.outputs.find(*item.rarity);
        if (matching != node.outputs.end()) return matching->first;
    }
    return "miss";
}

bool round_matches(const Json& params, std::uint64_t task_round) {
    const auto target = static_cast<std::uint64_t>(integer(params, "round", 1));
    const auto comparison = text(params, "comparison", "=");
    if (comparison == ">=") return task_round >= target;
    if (comparison == "<=") return task_round <= target;
    if (comparison == "!=") return task_round != target;
    return task_round == target;
}

struct Round {
    const FlowGraph& graph;
    const FlowActions& actions;
    std::vector<unsigned> counters;
    std::uint64_t task_round;
    CycleBudget budget;

    std::size_t follow(const FlowNode& node, std::string_view port) {
        const auto next = node.outputs.find(port);
        if (next == node.outputs.end()) invalid("执行路径缺少连线（" + node.id + "）");
        const auto destination = next->second.to;
        budget.arrive(destination, graph.nodes[destination], task_round);
        if (next->second.delay_seconds > 0) actions.steps.wait(next->second.delay_seconds);
        if (node.cycle_region) actions.steps.wait(0.001);
        return destination;
    }

    std::size_t use_continuously(const FlowNode& node) {
        const auto& check = graph.nodes[*node.continuous_check];
        actions.use_continuously(node.step, [&](const ReadReforgeItem& read_updated_item) {
            follow(node, "next");
            if (actions.match_affixes(check.step.params, read_updated_item)) return true;
            follow(check, "miss");
            return false;
        }, flag(check.step.params, "clear_clipboard_before_copy", true));
        return follow(check, "match");
    }

    std::string_view loop_port(std::size_t index, const Step& step) {
        auto& passed = counters[index];
        const auto count = static_cast<unsigned>(integer(step.params, "loop_count", 1));
        if (!step.enabled || flag(step.params, "legacy_empty") || (count && passed >= count)) {
            passed = 0;
            return "exit";
        }
        if (passed) actions.steps.wait(number(step.params, "interval"));
        if (count || !passed) ++passed;
        return "body";
    }

    std::string_view detect_port(const FlowNode& node) {
        const auto& step = node.step;
        if (!step.enabled || flag(step.params, "legacy_empty")) return "miss";
        const ItemDetectionChecks checks{
            .rarity = flag(step.params, "rarity_check_enabled"),
            .unidentified = flag(step.params, "unidentified_check_enabled"),
            .corruption = flag(step.params, "corruption_check_enabled"),
            .affix_count = node.affix_count_check.has_value(),
            .clear_clipboard_before_copy = flag(step.params, "clear_clipboard_before_copy"),
        };
        const auto item = actions.steps.detect(checks);
        if (!item.present) return "miss";
        if (checks.corruption && item.corrupted && node.outputs.contains("corrupted")) return "corrupted";
        if (checks.unidentified && item.unidentified && node.outputs.contains("unidentified")) return "unidentified";
        if (node.affix_count_check) {
            if (!item.affix_counts) return "affix_skip";
            return node.affix_count_check->matches(*item.affix_counts) ? "affix_match" : "affix_miss";
        }
        return checks.rarity ? rarity_port(node, item) : "found";
    }

    std::string_view inventory_start_port(const FlowNode& node) {
        const auto& step = node.step;
        const bool move = step.enabled &&
            (!flag(step.params, "condition_enabled", true) || round_matches(step.params, task_round));
        if (move && actions.steps.perform(step, false) == Flow::stop) return {};
        if (node.outputs.contains("next")) return "next";
        return move ? "hit" : "miss";
    }

    std::string_view text_detection_port(const Step& step) {
        if (!step.enabled) return "miss";
        const auto clipboard = actions.copy_text_for_detection();
        const auto min_matches = integer(step.params, "min_matches", 1);
        return matches_clipboard_text(clipboard, text(step.params, "match_text"), min_matches) ? "hit" : "miss";
    }

    std::string_view advance(std::size_t index, const FlowNode& node) {
        const auto& step = node.step;
        const auto& type = step.type;
        if (type == "loop_start") return loop_port(index, step);
        if (type == "item_detection") return detect_port(node);
        if (type == "text_detection") return text_detection_port(step);
        if (type == "move_to_inventory_start") return inventory_start_port(node);
        if (type == "reforge_item") return step.enabled && actions.match_affixes(step.params, {}) ? "match" : "miss";
        if (type == "item_detection_branch_start") return step.enabled ? "next" : "skip";
        if (!step.enabled || type == "start" || type == "continue") return "next";
        if (type == "loop_break") {
            counters[*node.linked_control] = 0;
            return "next";
        }
        return actions.steps.perform(step, false) == Flow::stop ? "" : "next";
    }
};

struct StoredTaskSteps {
    const Json& entries;
    bool graph;
    std::set<std::string> reachable;

    const Json& step(const Json& entry) const { return graph ? member(entry, "step") : entry; }
    bool is_reachable(const Json& entry) const { return !graph || reachable.contains(text(entry, "id")); }
};

StoredTaskSteps stored_steps(const Json& task) {
    const auto& graph = member(task, "flow_graph");
    if (graph.is_object()) return {member(graph, "nodes"), true, reachable_graph_nodes(graph)};
    return {member(task, "execution_steps"), false, {}};
}

}

std::set<std::string> task_references(const Json& task, bool enabled_only) {
    std::set<std::string> references;
    const auto stored = stored_steps(task);
    for (const auto& entry : stored.entries) {
        if (!stored.is_reachable(entry)) continue;
        const auto& step = stored.step(entry);
        if (text(step, "type") == "reference_task" && (!enabled_only || flag(step, "enabled", true))) {
            references.insert(text(member(step, "params"), "task_id"));
        }
    }
    return references;
}

void reject_removed_task_nodes(const Json& task) {
    const auto stored = stored_steps(task);
    std::size_t number = 0;
    for (const auto& entry : stored.entries) {
        ++number;
        if (!stored.is_reachable(entry)) continue;
        const auto label = text(member(ports(), text(stored.step(entry), "type")), "removed");
        if (label.empty()) continue;
        const auto position = "第 " + std::to_string(number) + (stored.graph ? " 个节点" : " 步");
        throw std::runtime_error("任务「" + text(task, "name") + "」的" + position + "「" + label + "」已停用，请在流程图中替换。");
    }
}

void reject_removed_task_chain(const Json& tasks, std::string_view root) {
    std::set<std::string> visited;
    std::vector<std::string> pending{std::string(root)};
    while (!pending.empty()) {
        auto id = std::move(pending.back());
        pending.pop_back();
        if (!visited.insert(id).second) continue;
        const auto& task = member(tasks, id);
        if (!task.is_object() || (id != root && !flag(task, "is_subtask"))) continue;
        reject_removed_task_nodes(task);
        const auto children = task_references(task, true);
        pending.insert(pending.end(), children.begin(), children.end());
    }
}

FlowGraph compile_graph(const Json& graph) {
    const auto& version = member(graph, "version");
    if (!version.is_number_integer() || (version != 1 && version != 2)) invalid("不支持此流程图版本");
    FlowGraph result;
    const auto index = read_nodes(member(graph, "nodes"), result);
    const auto reachable = reachable_graph_nodes(graph);
    read_edges(member(graph, "edges"), index, reachable, result);
    validate_controls(index, reachable, version == 1, result);
    if (mark_cycle_regions(result)) {
        result.cycle_limit = read_cycle_limit(member(graph, "max_steps"));
    }
    return result;
}

Flow execute_graph(const FlowGraph& graph, const FlowActions& actions, std::uint64_t task_round) {
    Round round{graph, actions, std::vector<unsigned>(graph.nodes.size()), task_round, CycleBudget(graph)};
    for (auto index = graph.entry;;) {
        actions.guard();
        const auto& node = graph.nodes[index];
        if (node.step.type == "end") return Flow::proceed;
        if (node.step.type == "stop") return Flow::stop;
        if (node.continuous_check) {
            index = round.use_continuously(node);
            continue;
        }
        const auto port = round.advance(index, node);
        if (port.empty()) return Flow::stop;
        index = round.follow(node, port);
    }
}

}
