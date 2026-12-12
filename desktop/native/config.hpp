#pragma once

#include "workflow.hpp"

#include <filesystem>
#include <optional>
#include <map>
#include <string_view>

namespace poe {

void write_text_file(const std::filesystem::path& file, std::string_view contents);

struct MainWindowSize {
    int width;
    int height;
    bool maximized;
    bool operator==(const MainWindowSize&) const = default;
};

class ConfigStore {
public:
    explicit ConfigStore(std::filesystem::path directory);
    const Json& documents() const { return documents_; }
    std::optional<MainWindowSize> load_main_window_size() const;
    void save_main_window_size(const MainWindowSize& size) const;
    const Json& versions() const { return versions_; }
    Json changed_document(const Json& change) const;
    void save(std::string_view document, Json value);
    const Json& update_settings(const Json& changes);
    std::string import_task(const std::filesystem::path& source);
    void export_task(std::string_view id, const std::filesystem::path& target) const;

private:
    std::filesystem::path directory_;
    Json documents_;
    Json versions_ = {{"timing", 0}, {"reforge", 0}, {"coordinates", 0}, {"inventory", 0}, {"settings", 0}};
    using Entry = std::pair<std::string, std::string>;
    std::map<Entry, std::uint64_t> modified_;
    void record_changes(std::string_view document, const Json& next);
};

}
