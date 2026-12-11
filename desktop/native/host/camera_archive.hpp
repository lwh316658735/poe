#pragma once

#include "camera_files.hpp"
#include <functional>
#include <nlohmann/json.hpp>

namespace poe {

class CameraArchive {
public:
    struct Status { std::string_view state; int zoom = 0; nlohmann::json profile = nullptr; std::size_t files = 0; };
    static constexpr std::size_t max_profile_size = 512 * 1024;
    struct Prepared {
        camera_files::Bytes index;
        std::string expected;
    };

    explicit CameraArchive(std::filesystem::path directory,
                           std::function<void()> require_closed = camera_files::require_game_closed);
    Status status() const;
    Prepared prepare() const;
    Status apply(std::string_view expected, std::string_view overlay, int zoom,
                 std::span<const std::uint8_t> index, std::span<const std::uint8_t> bundle,
                 const nlohmann::json& profile = nullptr) const;
    Status restore() const;

    static bool valid_overlay(std::string_view name);
    static bool valid_zoom(int tenths) { return tenths >= 12 && tenths <= 100; }

private:
    std::filesystem::path bundles_;
    std::filesystem::path storage_;
    std::function<void()> require_closed_;
};

}
