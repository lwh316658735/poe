#pragma once

#include "workflow.hpp"

#include <filesystem>
#include <optional>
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
    bool has_local_data() const;
    std::optional<MainWindowSize> load_main_window_size() const;
    void save_main_window_size(const MainWindowSize& size) const;
    void save(std::string_view document, Json value);
    const Json& update_settings(const Json& changes);
    void import_legacy(const std::filesystem::path& source);
    std::string import_task(const std::filesystem::path& source);
    void export_task(std::string_view id, const std::filesystem::path& target) const;

private:
    std::filesystem::path directory_;
    Json documents_;
};

}
