#include "resource_index_reader.hpp"
#include "../win_text.hpp"

#include <algorithm>
#include <utility>

namespace poe {
namespace {

constexpr std::uint64_t maximum_bundle_size = 256 * 1024 * 1024;
constexpr DWORD read_chunk_size = 1024 * 1024;
constexpr DWORD read_sharing = FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE;

struct CloseFile {
    void operator()(void* file) const { CloseHandle(file); }
};
using FileHandle = std::unique_ptr<void, CloseFile>;

std::filesystem::path bundle_path(std::string_view name) {
    if (name.empty() || name.size() > 4096 || name.find_first_of("\\:*?\"<>|") != name.npos ||
        std::ranges::any_of(name, [](unsigned char c) { return c < 32; })) {
        throw std::runtime_error("资源包路径无效");
    }
    for (std::size_t start = 0; start <= name.size();) {
        const auto end = name.find('/', start);
        const auto part = name.substr(start, end - start);
        if (part.empty() || part.back() == '.' || part.back() == ' ') throw std::runtime_error("资源包路径无效");
        if (end == name.npos) break;
        start = end + 1;
    }
    auto path = std::filesystem::path(wide(name));
    path += L".bundle.bin";
    return path;
}

std::wstring final_path(HANDLE file) {
    std::wstring path(32768, L'\0');
    const auto length = GetFinalPathNameByHandleW(file, path.data(), static_cast<DWORD>(path.size()), FILE_NAME_NORMALIZED);
    if (!length || length >= path.size()) throw std::runtime_error("无法核对资源包路径");
    path.resize(length);
    return path;
}

void require_bundle_inside(HANDLE file, const std::filesystem::path& root) {
    const auto raw = CreateFileW(root.c_str(), FILE_READ_ATTRIBUTES, read_sharing, nullptr, OPEN_EXISTING,
                                 FILE_FLAG_BACKUP_SEMANTICS, nullptr);
    if (raw == INVALID_HANDLE_VALUE) throw std::runtime_error("无法打开 Bundles2 目录");
    const FileHandle root_handle(raw);
    const auto expected = final_path(root_handle.get()) + L"\\";
    const auto actual = final_path(file);
    const auto length = static_cast<int>(expected.size());
    if (actual.size() <= expected.size() ||
        CompareStringOrdinal(expected.data(), length, actual.data(), length, TRUE) != CSTR_EQUAL) {
        throw std::runtime_error("资源包位于 Bundles2 目录之外");
    }
}

BY_HANDLE_FILE_INFORMATION file_info(HANDLE file) {
    BY_HANDLE_FILE_INFORMATION info{};
    if (GetFileType(file) != FILE_TYPE_DISK || !GetFileInformationByHandle(file, &info)) {
        throw std::runtime_error("无法读取资源包文件信息");
    }
    return info;
}

FileHandle open_for_read(const std::filesystem::path& path, bool bundle) {
    const auto raw = CreateFileW(path.c_str(), GENERIC_READ, read_sharing,
                                 nullptr, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    if (raw != INVALID_HANDLE_VALUE) return FileHandle(raw);
    const auto error = GetLastError();
    if (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND) {
        throw std::runtime_error(bundle ? "找不到资源包，请确认游戏下载完整并重新加载索引" :
            "找不到 Bundles2\\_.index.bin，请选择流放之路的游戏目录");
    }
    throw std::runtime_error("无法打开游戏资源文件，请检查目录权限或游戏是否正在更新");
}

std::vector<std::uint8_t> read_resource(const std::filesystem::path& directory, const std::filesystem::path& bundle,
                                       std::stop_token stop) {
    const auto root = directory / L"Bundles2";
    const auto file = open_for_read(root / (bundle.empty() ? std::filesystem::path(L"_.index.bin") : bundle), !bundle.empty());
    if (!bundle.empty()) require_bundle_inside(file.get(), root);
    const auto original = file_info(file.get());
    const auto size = (static_cast<std::uint64_t>(original.nFileSizeHigh) << 32) | original.nFileSizeLow;
    if (!size || size > maximum_bundle_size) throw std::runtime_error("游戏资源文件为空或超过 256 MiB");
    if (stop.stop_requested()) return {};

    std::vector<std::uint8_t> bytes(static_cast<std::size_t>(size));
    for (std::size_t offset = 0; offset < bytes.size();) {
        if (stop.stop_requested()) return {};
        const auto chunk = static_cast<DWORD>(std::min<std::size_t>(bytes.size() - offset, read_chunk_size));
        DWORD count = 0;
        if (!ReadFile(file.get(), bytes.data() + offset, chunk, &count, nullptr) || count != chunk) {
            throw std::runtime_error("游戏资源文件读取中断，请在游戏更新完成后重试");
        }
        offset += count;
    }
    const auto current = file_info(file.get());
    if (current.nFileSizeHigh != original.nFileSizeHigh || current.nFileSizeLow != original.nFileSizeLow ||
        CompareFileTime(&current.ftLastWriteTime, &original.ftLastWriteTime) != 0) {
        throw std::runtime_error("游戏资源文件在读取时发生变化，请重新加载");
    }
    return bytes;
}

}

std::vector<std::uint8_t> read_game_resource_bundle(const std::filesystem::path& directory, std::string_view name) {
    return read_resource(directory, bundle_path(name), {});
}

const std::filesystem::path& ResourceIndexReader::directory_for(std::string_view index_id) const {
    if (index_id_.empty() || index_id != index_id_) throw std::runtime_error("资源索引已切换，请重新选择资源");
    return selected_directory_;
}

Json ResourceIndexReader::command(HWND owner, std::string_view method, const Json& params,
                                  std::string_view saved_directory) {
    auto id = text(params, "requestId");
    if (id.empty() || id.size() > 128) throw std::runtime_error("资源索引请求无效");
    if (method == "resources.cancel") {
        cancel(id);
        return Json::object();
    }
    if (method == "resources.bundle") {
        start(std::move(id), directory_for(text(params, "indexId")), bundle_path(text(params, "bundle")));
        return Json::object();
    }
    if (method != "resources.open") throw std::runtime_error("未知的游戏资源命令");

    const auto mode = text(params, "mode");
    if (mode == "choose") {
        const auto directory = pick_folder(owner, L"选择流放之路游戏目录");
        if (!directory) return nullptr;
        selected_directory_ = *directory;
    } else if (mode == "reload") {
        const auto directory = text(params, "directory");
        if (directory == saved_directory) selected_directory_ = std::filesystem::path(wide(directory));
        else if (directory != utf8(selected_directory_.native())) throw std::runtime_error("请重新选择游戏目录");
    } else {
        throw std::runtime_error("游戏资源打开方式无效");
    }
    if (!selected_directory_.is_absolute()) throw std::runtime_error("请先选择流放之路的游戏目录");
    const auto directory = utf8(selected_directory_.native());
    start(id, selected_directory_);
    index_id_ = std::move(id);
    return {{"directory", directory}};
}

void ResourceIndexReader::start(std::string id, const std::filesystem::path& directory, std::filesystem::path bundle) {
    std::scoped_lock lock(mutex_);
    if (!worker_.joinable()) worker_ = std::jthread([this](std::stop_token stop) { run(stop); });
    active_stop_.request_stop();
    active_stop_ = std::stop_source{};
    active_id_ = id;
    pending_ = Request{std::move(id), directory, std::move(bundle), active_stop_.get_token()};
    result_.reset();
    changed_.notify_one();
}

void ResourceIndexReader::cancel(std::string_view id) {
    std::scoped_lock lock(mutex_);
    if (id != active_id_) return;
    active_stop_.request_stop();
    active_id_.clear();
    pending_.reset();
    result_.reset();
}

void ResourceIndexReader::run(std::stop_token stop) {
    std::stop_callback shutdown(stop, [this] {
        std::scoped_lock lock(mutex_);
        active_stop_.request_stop();
    });
    while (!stop.stop_requested()) {
        std::unique_lock lock(mutex_);
        if (!changed_.wait(lock, stop, [this] { return pending_.has_value(); }) || stop.stop_requested()) return;
        auto request = std::move(*pending_);
        pending_.reset();
        lock.unlock();

        Result result{std::move(request.id), !request.bundle.empty(), {}, {}};
        try {
            result.bytes = read_resource(request.directory, request.bundle, request.stop);
        } catch (const std::exception& error) {
            result.error = error.what();
        }
        lock.lock();
        if (!request.stop.stop_requested()) result_ = std::move(result);
    }
}

void ResourceIndexReader::forward(const SendBuffer& send_buffer, const SendMessage& send_message) {
    std::optional<Result> result;
    {
        std::scoped_lock lock(mutex_);
        if (!result_) return;
        result = std::exchange(result_, std::nullopt);
        active_id_.clear();
    }
    if (result->error.empty()) {
        try {
            send_buffer(result->bytes, {{"kind", result->bundle ? "resources.bundle" : "resources.index"}, {"requestId", result->id}});
            return;
        } catch (const std::exception& error) {
            result->error = error.what();
        }
    }
    send_message({{"v", 1}, {"event", "resources.error"}, {"data", {
        {"requestId", result->id}, {"message", result->error}
    }}});
}

}
