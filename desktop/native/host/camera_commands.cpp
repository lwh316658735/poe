#include "camera_commands.hpp"
#include "resource_index_reader.hpp"

namespace poe {
namespace {

using namespace std::chrono_literals;
constexpr auto session_lifetime = 2min;

Json status_json(CameraArchive::Status status) {
    return {{"state", status.state}, {"zoom", status.zoom}, {"profile", std::move(status.profile)}, {"files", status.files}};
}

int bounded_integer(const Json& params, const char* name, int minimum, int maximum) {
    const auto field = params.find(name);
    if (field == params.end() || !field->is_number_integer() || *field < minimum || *field > maximum) {
        throw std::runtime_error("优化补丁参数无效");
    }
    return field->get<int>();
}

void report(Browser& browser, std::string_view id, const Json& data) {
    Json result = {{"requestId", id}};
    result.update(data);
    browser.send({{"v", 1}, {"event", "resources.optimization.result"}, {"data", result}});
}

}

Json CameraCommands::command(std::string_view method, const Json& params, const std::filesystem::path& directory, Browser& browser) {
    const auto request = text(params, "requestId");
    if (request.empty() || request.size() > 128) throw std::runtime_error("优化补丁请求无效");
    if (method == "cancel") {
        if (session_ && session_->id == text(params, "operation") && session_->directory == directory) {
            if (job_.valid()) session_->abandoned = true;
            else reset();
        }
        return nullptr;
    }
    if (job_.valid()) throw std::runtime_error("优化补丁正在处理，请稍候");
    if (method == "status" || method == "restore") {
        if (session_) throw std::runtime_error("优化补丁正在处理，请稍候");
        start(request, [directory, restore = method == "restore"] {
            const CameraArchive archive(directory);
            return Result{status_json(restore ? archive.restore() : archive.status()), {}, {}};
        });
    } else if (method == "begin") {
        if (session_) throw std::runtime_error("优化补丁正在处理，请稍候");
        const auto id = text(params, "operation");
        const auto overlay = "poedesktop_camera_" + id;
        const auto zoom = bounded_integer(params, "zoom", 0, 100);
        auto profile = params.value("profile", Json(nullptr));
        if (!CameraArchive::valid_overlay(overlay) || (!CameraArchive::valid_zoom(zoom) && !(zoom == 0 && profile.is_object())) ||
            (!profile.is_null() && (!profile.is_object() || profile.dump().size() > CameraArchive::max_profile_size))) {
            throw std::runtime_error("游戏资源补丁配置无效");
        }
        session_ = Session{id, overlay, directory, {}, std::chrono::steady_clock::now() + session_lifetime, zoom, std::move(profile)};
        start(request, [directory, overlay] {
            auto prepared = CameraArchive(directory).prepare();
            return Result{{{"overlay", overlay}}, std::move(prepared.index), std::move(prepared.expected)};
        });
    } else if (!handle_session(method, params, directory, browser)) {
        throw std::runtime_error("未知的优化补丁命令");
    }
    return nullptr;
}

bool CameraCommands::handle_session(std::string_view method, const Json& params,
                                    const std::filesystem::path& directory, Browser& browser) {
    if (!session_ || session_->id != text(params, "operation") || session_->directory != directory || session_->expected.empty()) {
        throw std::runtime_error("优化补丁会话已失效，请重新打开游戏优化");
    }
    session_->expires = std::chrono::steady_clock::now() + session_lifetime;
    const auto request = text(params, "requestId");
    if (method == "bundle") {
        start(request, [directory, bundle = text(params, "bundle")] {
            return Result{nullptr, read_game_resource_bundle(directory, bundle), {}};
        });
    } else if (method == "upload") {
        if (upload_.lifetime) throw std::runtime_error("优化补丁正在传输");
        index_size_ = bounded_integer(params, "indexSize", 1, static_cast<int>(camera_files::max_index_size));
        const auto size = bounded_integer(params, "bundleSize", 1, static_cast<int>(camera_files::max_overlay_size));
        upload_ = browser.send_writable_buffer(index_size_ + size, {{"kind", "resources.optimization.upload"}, {"requestId", request}});
    } else if (method == "commit") {
        if (!upload_.lifetime) throw std::runtime_error("优化补丁尚未传输完成");
        start(request, [session = *session_, bytes = upload_.data, index_size = index_size_] {
            const CameraArchive archive(session.directory);
            // Use a private snapshot for validation and publication.
            const camera_files::Bytes patch(bytes.begin(), bytes.end());
            const std::span data(patch);
            return Result{status_json(archive.apply(session.expected, session.overlay, session.zoom,
                data.first(index_size), data.subspan(index_size), session.profile)), {}, {}};
        });
    } else {
        return false;
    }
    return true;
}

void CameraCommands::start(std::string id, std::function<Result()> action) {
    request_ = std::move(id);
    job_ = std::async(std::launch::async, std::move(action));
}

void CameraCommands::reset() {
    session_.reset();
    upload_ = {};
    index_size_ = 0;
}

void CameraCommands::forward(Browser& browser) {
    if (!job_.valid()) {
        if (session_ && std::chrono::steady_clock::now() >= session_->expires) reset();
        return;
    }
    if (job_.wait_for(0ms) != std::future_status::ready) return;
    try {
        auto result = job_.get();
        if (session_ && session_->abandoned) { reset(); return; }
        if (!result.expected.empty()) session_->expected = std::move(result.expected);
        if (!result.bytes.empty()) {
            browser.send_read_only_buffer(result.bytes, {{"kind", "resources.optimization.bytes"}, {"requestId", request_}});
        }
        if (upload_.lifetime) reset();
        report(browser, request_, {{"result", std::move(result.data)}});
    } catch (const std::exception& error) {
        if (!session_ || !session_->abandoned) report(browser, request_, {{"error", error.what()}});
        reset();
    }
}

}
