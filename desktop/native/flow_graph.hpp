#pragma once

#include "items.hpp"

#include <cstdint>
#include <map>
#include <set>

namespace poe {

struct FlowTransition {
    std::size_t to;
    double delay_seconds;
};

struct FlowNode {
    std::string id;
    Step step;
    std::map<std::string, FlowTransition, std::less<>> outputs;
    std::optional<std::size_t> linked_control;
    std::optional<std::size_t> cycle_region;
    std::optional<std::size_t> continuous_check;
    std::optional<AffixCountCheck> affix_count_check = std::nullopt;
};

struct FlowGraph {
    std::vector<FlowNode> nodes;
    std::size_t entry = 0;
    std::optional<std::size_t> cycle_limit;
};

using ReadReforgeItem = std::function<Item(const Json&)>;
using ContinuousItemCheck = std::function<bool(const ReadReforgeItem& read_updated_item)>;

struct FlowActions {
    const Execution& steps;
    std::function<void()> guard;
    std::function<bool(const Json&, const ReadReforgeItem&)> match_affixes;
    std::function<void(const Step&, const ContinuousItemCheck&, bool clear_before_copy)> use_continuously;
    std::function<std::string()> copy_text_for_detection;
};

FlowGraph compile_graph(const Json& graph);
Flow execute_graph(const FlowGraph& graph, const FlowActions& actions, std::uint64_t task_round);
std::set<std::string> task_references(const Json& task, bool enabled_only);
void reject_removed_task_nodes(const Json& task);
void reject_removed_task_chain(const Json& tasks, std::string_view root);

}
