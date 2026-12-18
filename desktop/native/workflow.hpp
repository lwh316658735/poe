#pragma once

#include <functional>
#include <optional>
#include <string>
#include <string_view>
#include <vector>
#include <nlohmann/json.hpp>

namespace poe {

using Json = nlohmann::json;

std::string text(const Json& object, std::string_view key, std::string fallback = {});
bool flag(const Json& object, std::string_view key, bool fallback = false);
int integer(const Json& object, std::string_view key, int fallback = 0);
double number(const Json& object, std::string_view key, double fallback = 0.0);
const Json& member(const Json& object, std::string_view key);

enum class Flow { proceed, next_loop, break_loop, next_cycle, stop };

struct Step {
    std::string type;
    Json params;
    bool enabled;
    std::size_t number;
    std::vector<Step> children;
};

struct ItemDetectionChecks {
    bool rarity = false;
    bool unidentified = false;
    bool corruption = false;
    bool affix_count = false;
    bool clear_clipboard_before_copy = false;
};

struct AffixCounts {
    std::size_t prefix = 0;
    std::size_t suffix = 0;
};

struct ItemDetection {
    bool present = false;
    std::optional<std::string> rarity;
    bool unidentified = false;
    bool corrupted = false;
    std::optional<AffixCounts> affix_counts = std::nullopt;
};

struct Execution {
    std::function<void(double)> wait;
    std::function<Flow(const Step&, bool)> perform;
    std::function<ItemDetection(ItemDetectionChecks)> detect;
    std::function<void(const std::string&)> log;
};

Json migrate_steps(const Json& legacy);
std::vector<Step> compile_steps(const Json& sequence);
Flow execute_steps(const std::vector<Step>& steps, const Execution& actions, bool in_loop = false);
bool matches_clipboard_text(std::string_view clipboard, std::string_view match_text, int min_matches);
ItemDetection parse_item_detection(std::string_view clipboard, ItemDetectionChecks checks);
std::optional<std::string_view> item_rarity_field(std::string_view line);
std::optional<std::string> item_rarity(std::string_view clipboard);
bool valid_rarity(std::string_view value);

}
