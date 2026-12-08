#pragma once

#include "workflow.hpp"

#include <filesystem>
#include <string_view>

namespace poe {

void write_text_file(const std::filesystem::path& file, std::string_view contents);

class ConfigStore {
public:
    explicit ConfigStore(std::filesystem::path directory);
    const Json& documents() const { return documents_; }
    bool has_local_data() const;
    void save(std::string_view document, Json value);
    void import_legacy(const std::filesystem::path& source);
    std::string import_task(const std::filesystem::path& source);
    void export_task(std::string_view id, const std::filesystem::path& target) const;

private:
    std::filesystem::path directory_;
    Json documents_;
};

}
