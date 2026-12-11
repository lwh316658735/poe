#include "camera_archive.hpp"
#include "camera_patch_format.hpp"

#include <nlohmann/json.hpp>
#include <algorithm>
#include <optional>

namespace poe {
namespace {

namespace fs = std::filesystem;
using nlohmann::json;
using namespace camera_files;
constexpr std::string_view overlay_prefix = "poedesktop_camera_";
constexpr auto state_limit = 2 * CameraArchive::max_profile_size + 16 * 1024;

struct Paths {
    const fs::path& bundles;
    const fs::path& storage;

    fs::path index() const { return bundles / L"_.index.bin"; }
    fs::path backup() const { return storage / L"original.index.bin"; }
    fs::path state() const { return storage / L"state.json"; }
    fs::path staged_index() const { return storage / L"index.stage"; }
    fs::path overlay(std::string_view name) const { return bundles / (std::string(name) + ".bundle.bin"); }
};

struct Version {
    std::string index;
    std::string bundle;
    std::string digest;
    int zoom = 0;
    json profile = nullptr;
    std::size_t files = 0;
};

struct State {
    Version current;
    std::string base;
    std::optional<Version> pending;
};

bool is_hex(std::string_view value, std::size_t length) {
    return value.size() == length && std::ranges::all_of(value, [](char ch) {
        return (ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f');
    });
}

void require_state(bool valid) {
    if (!valid) throw std::runtime_error("优化补丁的备份或操作记录无法验证，请使用启动器检查游戏文件");
}

Version read_version(const json& value, std::string_view baseline) {
    require_state(value.at("zoom").is_number_integer() && value.at("zoom") >= 0 && value.at("zoom") <= 100);
    Version version{value.at("index"), value.at("bundle"), value.at("digest"), value.at("zoom")};
    version.profile = value.value("profile", json(nullptr));
    version.files = value.value("files", version.bundle.empty() ? std::size_t{0} : std::size_t{1});
    require_state(is_hex(version.index, 64));
    if (version.bundle.empty()) {
        require_state(version.index == baseline && version.digest.empty() && version.zoom == 0 && !version.files && version.profile.is_null());
    } else {
        require_state(CameraArchive::valid_overlay(version.bundle) && is_hex(version.digest, 64) &&
            (CameraArchive::valid_zoom(version.zoom) || (!version.zoom && version.profile.is_object())) &&
            version.index != baseline && version.files && (version.profile.is_null() || version.profile.is_object()));
    }
    return version;
}

std::optional<State> read_state(const Paths& paths) {
    if (!camera_files::exists(paths.state())) return std::nullopt;
    const auto file = camera_files::open(paths.state());
    const auto bytes = read(file.get(), state_limit);
    try {
        const auto value = json::parse(bytes);
        const auto base = value.at("base").get<std::string>();
        require_state(value.at("version") == 1 && is_hex(base, 64));
        State result{read_version(value.at("current"), base), base, {}};
        const auto& pending = value.at("pending");
        if (!pending.is_null()) {
            result.pending = read_version(pending, base);
            require_state(result.pending->index != result.current.index && result.pending->bundle != result.current.bundle);
        }
        return result;
    } catch (const json::exception&) {
        require_state(false);
        return std::nullopt;
    }
}

json version_json(const Version& version) {
    return {{"index", version.index}, {"bundle", version.bundle}, {"digest", version.digest}, {"zoom", version.zoom},
            {"profile", version.profile}, {"files", version.files}};
}

void save_state(const Paths& paths, const State& state) {
    const json value = {{"version", 1}, {"base", state.base}, {"current", version_json(state.current)},
                        {"pending", state.pending ? version_json(*state.pending) : json(nullptr)}};
    const auto data = value.dump() + '\n';
    const auto stage = paths.storage / L"state.stage";
    write(stage, {reinterpret_cast<const std::uint8_t*>(data.data()), data.size()});
    publish(stage, paths.state(), true);
}

std::string checksum(const fs::path& path) {
    return digest(camera_files::open(path).get());
}

bool overlay_matches(const Paths& paths, const Version& version) {
    if (version.bundle.empty()) return true;
    const auto file = paths.overlay(version.bundle);
    return camera_files::exists(file) && checksum(file) == version.digest;
}

void discard_overlay(const Paths& paths, const Version& version) {
    if (!version.bundle.empty() && overlay_matches(paths, version)) discard(paths.overlay(version.bundle));
}

void clear_staging(const Paths& paths) {
    discard(paths.staged_index());
    discard(paths.storage / L"overlay.stage");
    discard(paths.storage / L"backup.stage");
    discard(paths.storage / L"state.stage");
}

void finish(const Paths& paths, State& state, std::string_view index) {
    const auto& pending = *state.pending;
    if (index == pending.index) {
        require_state(overlay_matches(paths, pending));
        discard_overlay(paths, state.current);
        state.current = pending;
    } else {
        require_state(index == state.current.index);
        discard_overlay(paths, pending);
    }
    state.pending.reset();
    clear_staging(paths);
    if (state.current.bundle.empty()) discard(paths.state());
    else save_state(paths, state);
}

std::optional<State> checked_state(const Paths& paths, std::string_view current) {
    auto state = read_state(paths);
    if (!state) return std::nullopt;
    if (state->pending && (state->pending->index == current || state->current.index == current)) finish(paths, *state, current);
    if (state->current.index != current || state->pending) {
        throw std::runtime_error("游戏资源索引已变化，请使用启动器验证或修复游戏文件。原索引备份已保留");
    }
    return state->current.bundle.empty() ? std::nullopt : std::move(state);
}

void replace_index(const Paths& paths, std::string_view expected, const std::function<void()>& require_closed) {
    auto file = camera_files::open(paths.index());
    if (digest(file.get()) != expected) throw std::runtime_error("游戏资源索引已变化，停止替换并保留备份");
    require_closed();
    // MoveFileEx cannot replace the destination while our read handle is still open.
    file.reset();
    publish(paths.staged_index(), paths.index(), true);
}

}

CameraArchive::CameraArchive(fs::path directory, std::function<void()> require_closed)
    : bundles_(directory / L"Bundles2"), storage_(directory / L".poe-desktop-camera"),
      require_closed_(std::move(require_closed)) {
    if (!directory.is_absolute()) throw std::runtime_error("请先打开流放之路的资源索引");
    require_directory(directory);
    require_directory(bundles_);
}

bool CameraArchive::valid_overlay(std::string_view name) {
    return name.starts_with(overlay_prefix) && is_hex(name.substr(overlay_prefix.size()), 32);
}

CameraArchive::Status CameraArchive::status() const {
    const Paths paths{bundles_, storage_};
    if (!fs::exists(storage_)) return {"original"};
    const auto guard = lock(storage_);
    auto state = read_state(paths);
    if (!state || !state->pending) clear_staging(paths);
    if (!state) return {"original"};
    const auto live = checksum(paths.index());
    if (state->pending && (live == state->current.index || live == state->pending->index)) {
        require_closed_();
        finish(paths, *state, live);
    }
    if (state->pending || live != state->current.index) return {"changed"};
    if (state->current.bundle.empty()) return {"original"};
    return {overlay_matches(paths, state->current) ? "applied" : "damaged", state->current.zoom,
        state->current.profile, state->current.files};
}

CameraArchive::Prepared CameraArchive::prepare() const {
    require_closed_();
    const auto guard = lock(storage_);
    const Paths paths{bundles_, storage_};
    const auto active = camera_files::open(paths.index());
    auto expected = digest(active.get());
    const auto state = checked_state(paths, expected);
    if (!state) return {read(active.get(), max_index_size), std::move(expected)};
    const auto baseline = camera_files::open(paths.backup());
    require_state(digest(baseline.get()) == state->base);
    return {read(baseline.get(), max_index_size), std::move(expected)};
}

CameraArchive::Status CameraArchive::apply(std::string_view expected, std::string_view overlay, int zoom,
                                          std::span<const std::uint8_t> index, std::span<const std::uint8_t> bundle,
                                          const json& profile) const {
    require_closed_();
    const auto multi = profile.is_object() && profile.dump().size() <= max_profile_size;
    if (!valid_overlay(overlay) || (!valid_zoom(zoom) && !(multi && !zoom)) || (!profile.is_null() && !multi) ||
        index.size() > max_index_size || bundle.size() > max_overlay_size) {
        throw std::runtime_error("优化补丁数据无效");
    }
    const auto files = validate_resource_patch(index, bundle, overlay, zoom, multi);
    const auto guard = lock(storage_);
    const Paths paths{bundles_, storage_};
    auto active = camera_files::open(paths.index());
    const auto live = digest(active.get());
    if (live != expected) throw std::runtime_error("游戏资源索引已变化，请重新加载后再试");
    auto state = checked_state(paths, live).value_or(State{Version{live, {}, {}, 0}, live, {}});
    if (state.current.bundle.empty()) {
        const auto backup_stage = storage_ / L"backup.stage";
        write(backup_stage, read(active.get(), max_index_size));
        publish(backup_stage, paths.backup(), true);
    }
    active.reset();
    require_state(checksum(paths.backup()) == state.base);
    if (camera_files::exists(paths.overlay(overlay))) throw std::runtime_error("镜头资源包文件名已被占用，请重试");
    const auto staged_bundle = storage_ / L"overlay.stage";
    write(staged_bundle, bundle);
    write(paths.staged_index(), index);
    state.pending = Version{digest(index), std::string(overlay), digest(bundle), zoom, profile, files};
    require_state(checksum(staged_bundle) == state.pending->digest && checksum(paths.staged_index()) == state.pending->index);
    save_state(paths, state);
    publish(staged_bundle, paths.overlay(overlay), false);
    replace_index(paths, expected, require_closed_);
    finish(paths, state, state.pending->index);
    return {"applied", zoom, profile, files};
}

CameraArchive::Status CameraArchive::restore() const {
    require_closed_();
    const auto guard = lock(storage_);
    const Paths paths{bundles_, storage_};
    const auto live = checksum(paths.index());
    auto state = checked_state(paths, live);
    if (!state) return {"original"};
    const auto original = camera_files::open(paths.backup());
    require_state(digest(original.get()) == state->base);
    write(paths.staged_index(), read(original.get(), max_index_size));
    require_state(checksum(paths.staged_index()) == state->base);
    state->pending = Version{state->base, {}, {}, 0};
    save_state(paths, *state);
    replace_index(paths, live, require_closed_);
    finish(paths, *state, state->base);
    return {"original"};
}

}
