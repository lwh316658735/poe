#include "camera_files.hpp"

#include <wincrypt.h>
#include <tlhelp32.h>
#include <algorithm>
#include <array>
#include <stdexcept>

namespace poe::camera_files {
namespace {

constexpr DWORD chunk_size = 1024 * 1024;
constexpr DWORD absent = INVALID_FILE_ATTRIBUTES;

DWORD attributes(const std::filesystem::path& path) {
    const auto value = GetFileAttributesW(path.c_str());
    const auto error = GetLastError();
    if (value == absent && error != ERROR_FILE_NOT_FOUND && error != ERROR_PATH_NOT_FOUND) {
        throw std::runtime_error("无法检查优化补丁文件，请确认目录权限");
    }
    if (value != absent && (value & FILE_ATTRIBUTE_REPARSE_POINT)) {
        throw std::runtime_error("优化补丁路径包含链接，请选择实际游戏目录");
    }
    return value;
}

std::size_t file_size(HANDLE file, std::size_t limit) {
    LARGE_INTEGER size{};
    if (!GetFileSizeEx(file, &size) || size.QuadPart <= 0 || static_cast<std::uint64_t>(size.QuadPart) > limit) {
        throw std::runtime_error("优化补丁文件大小无效");
    }
    return static_cast<std::size_t>(size.QuadPart);
}

void rewind_file(HANDLE file) {
    if (!SetFilePointerEx(file, {}, nullptr, FILE_BEGIN)) throw std::runtime_error("无法定位优化补丁文件");
}

void read_chunk(HANDLE file, std::span<std::uint8_t> bytes) {
    DWORD count = 0;
    if (!ReadFile(file, bytes.data(), static_cast<DWORD>(bytes.size()), &count, nullptr) || count != bytes.size()) {
        throw std::runtime_error("读取优化补丁文件时中断，请重新加载");
    }
}

void check_hash(BOOL result) {
    if (!result) throw std::runtime_error("无法计算优化补丁文件校验值");
}

class Sha256 {
public:
    Sha256() {
        check_hash(CryptAcquireContextW(&provider_, nullptr, nullptr, PROV_RSA_AES, CRYPT_VERIFYCONTEXT));
        if (!CryptCreateHash(provider_, CALG_SHA_256, 0, 0, &hash_)) {
            CryptReleaseContext(provider_, 0);
            check_hash(FALSE);
        }
    }
    ~Sha256() {
        CryptDestroyHash(hash_);
        CryptReleaseContext(provider_, 0);
    }
    void add(std::span<const std::uint8_t> bytes) {
        check_hash(CryptHashData(hash_, bytes.data(), static_cast<DWORD>(bytes.size()), 0));
    }
    std::string finish() {
        std::array<BYTE, 32> bytes{};
        DWORD size = static_cast<DWORD>(bytes.size());
        check_hash(CryptGetHashParam(hash_, HP_HASHVAL, bytes.data(), &size, 0));
        std::string value;
        value.reserve(bytes.size() * 2);
        constexpr std::string_view hex = "0123456789abcdef";
        for (auto byte : bytes) {
            value.push_back(hex[byte >> 4]);
            value.push_back(hex[byte & 15]);
        }
        return value;
    }

private:
    HCRYPTPROV provider_{};
    HCRYPTHASH hash_{};
};

}

bool exists(const std::filesystem::path& path) {
    const auto value = attributes(path);
    if (value == absent) return false;
    if (value & FILE_ATTRIBUTE_DIRECTORY) throw std::runtime_error("优化补丁文件路径被目录占用");
    return true;
}

void require_directory(const std::filesystem::path& path) {
    const auto value = attributes(path);
    if (value == absent || !(value & FILE_ATTRIBUTE_DIRECTORY)) throw std::runtime_error("找不到优化补丁所需的目录");
}

File lock(const std::filesystem::path& directory) {
    std::filesystem::create_directory(directory);
    require_directory(directory);
    const auto path = directory / L"operation.lock";
    camera_files::exists(path);
    const auto value = CreateFileW(path.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_ALWAYS,
                                  FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
    if (value == INVALID_HANDLE_VALUE) throw std::runtime_error("优化补丁目录正被其他操作使用或无法写入");
    return File(value);
}

File open(const std::filesystem::path& path) {
    if (!camera_files::exists(path)) throw std::runtime_error("找不到优化补丁所需的索引或资源包");
    const auto value = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE, nullptr,
                                  OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    if (value == INVALID_HANDLE_VALUE) throw std::runtime_error("无法读取游戏资源，可能有游戏或更新程序正在写入");
    return File(value);
}

Bytes read(HANDLE file, std::size_t limit) {
    Bytes result(file_size(file, limit));
    rewind_file(file);
    for (std::size_t offset = 0; offset < result.size(); offset += chunk_size) {
        read_chunk(file, std::span(result).subspan(offset, std::min<std::size_t>(chunk_size, result.size() - offset)));
    }
    return result;
}

std::string digest(HANDLE file) {
    Sha256 hash;
    std::size_t remaining = file_size(file, max_index_size);
    Bytes buffer(std::min<std::size_t>(chunk_size, remaining));
    rewind_file(file);
    while (remaining) {
        auto chunk = std::span(buffer).first(std::min(remaining, buffer.size()));
        read_chunk(file, chunk);
        hash.add(chunk);
        remaining -= chunk.size();
    }
    return hash.finish();
}

std::string digest(std::span<const std::uint8_t> bytes) {
    Sha256 hash;
    hash.add(bytes);
    return hash.finish();
}

void discard(const std::filesystem::path& path) {
    if (camera_files::exists(path) && !DeleteFileW(path.c_str())) throw std::runtime_error("无法清理优化补丁文件");
}

void write(const std::filesystem::path& path, std::span<const std::uint8_t> bytes) {
    discard(path);
    const auto value = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (value == INVALID_HANDLE_VALUE) throw std::runtime_error("无法创建优化补丁暂存文件");
    const File file(value);
    for (std::size_t offset = 0; offset < bytes.size(); offset += chunk_size) {
        const auto size = static_cast<DWORD>(std::min<std::size_t>(chunk_size, bytes.size() - offset));
        DWORD count = 0;
        if (!WriteFile(file.get(), bytes.data() + offset, size, &count, nullptr) || count != size) {
            throw std::runtime_error("优化补丁写入失败，请检查磁盘剩余空间和权限");
        }
    }
    if (!FlushFileBuffers(file.get())) throw std::runtime_error("无法保存优化补丁暂存文件");
}

void publish(const std::filesystem::path& from, const std::filesystem::path& to, bool replace) {
    const DWORD flags = MOVEFILE_WRITE_THROUGH | (replace ? MOVEFILE_REPLACE_EXISTING : 0);
    if (!MoveFileExW(from.c_str(), to.c_str(), flags)) {
        throw std::runtime_error("无法发布优化补丁，请退出游戏和启动器后重试");
    }
}

void require_game_closed() {
    const auto value = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (value == INVALID_HANDLE_VALUE) throw std::runtime_error("无法确认游戏及启动器是否已退出");
    const File snapshot(value);
    PROCESSENTRY32W process{};
    process.dwSize = sizeof(process);
    if (!Process32FirstW(snapshot.get(), &process)) throw std::runtime_error("无法确认游戏及启动器是否已退出");
    do {
        const std::wstring_view name(process.szExeFile);
        const auto starts_with = [&](std::wstring_view prefix) {
            return name.size() >= prefix.size() && CompareStringOrdinal(name.data(), static_cast<int>(prefix.size()),
                prefix.data(), static_cast<int>(prefix.size()), TRUE) == CSTR_EQUAL;
        };
        if (starts_with(L"PathOfExile") || starts_with(L"WeGame") || starts_with(L"GameBaby")) {
            throw std::runtime_error("请完全退出流放之路及 WeGame 等启动器，再应用或还原优化");
        }
    } while (Process32NextW(snapshot.get(), &process));
    if (GetLastError() != ERROR_NO_MORE_FILES) throw std::runtime_error("无法确认游戏及启动器是否已退出");
}

}
