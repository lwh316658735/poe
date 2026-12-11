#pragma once

#include <windows.h>
#include <filesystem>
#include <memory>
#include <span>
#include <string>
#include <vector>

namespace poe::camera_files {

inline constexpr std::size_t max_index_size = 256 * 1024 * 1024;
inline constexpr std::size_t max_overlay_size = max_index_size;
using Bytes = std::vector<std::uint8_t>;
struct CloseHandle { void operator()(void* value) const { ::CloseHandle(value); } };
using File = std::unique_ptr<void, CloseHandle>;

bool exists(const std::filesystem::path& path);
void require_directory(const std::filesystem::path& path);
File lock(const std::filesystem::path& directory);
File open(const std::filesystem::path& path);
Bytes read(HANDLE file, std::size_t limit);
std::string digest(HANDLE file);
std::string digest(std::span<const std::uint8_t> bytes);
void write(const std::filesystem::path& path, std::span<const std::uint8_t> bytes);
void publish(const std::filesystem::path& from, const std::filesystem::path& to, bool replace);
void discard(const std::filesystem::path& path);
void require_game_closed();

}
