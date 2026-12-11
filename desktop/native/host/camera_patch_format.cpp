#include "camera_patch_format.hpp"

#include <algorithm>
#include <stdexcept>
#include <string>

namespace poe {
namespace {

constexpr std::size_t block_size = 256 * 1024;
constexpr std::size_t header_size = 60;
constexpr std::size_t record_size = 20;
// The current and legacy index hashes for metadata/characters/character.ot.
constexpr std::uint64_t character_hashes[]{0x1308246a6abc47da, 0x79c4d0a0f3a13530};

void require_patch(bool valid) {
    if (!valid) throw std::runtime_error("优化补丁校验失败，未替换游戏资源索引");
}

std::uint32_t word(const std::uint8_t* bytes) {
    std::uint32_t value = 0;
    for (int i = 0; i < 4; ++i) value |= static_cast<std::uint32_t>(bytes[i]) << (8 * i);
    return value;
}

class StoredBundle {
public:
    explicit StoredBundle(std::span<const std::uint8_t> bytes) : bytes_(bytes) {
        require_patch(bytes.size() >= header_size);
        size_ = word(bytes.data());
        const auto count = (size_ + block_size - 1) / block_size;
        payload_ = header_size + 4 * count;
        const auto stored_size = size_ + count * 2;
        require_patch(count && payload_ + stored_size == bytes.size() && word(bytes.data() + 4) == stored_size &&
            word(bytes.data() + 8) == payload_ - 12 && word(bytes.data() + 12) == 12 &&
            word(bytes.data() + 20) == size_ && word(bytes.data() + 28) == stored_size &&
            word(bytes.data() + 36) == count && word(bytes.data() + 40) == block_size);
        for (std::size_t block = 0; block < count; ++block) {
            const auto offset = payload_ + block * (block_size + 2);
            require_patch(word(bytes.data() + header_size + block * 4) == std::min(block_size, size_ - block * block_size) + 2 &&
                bytes[offset] == 0xcc && bytes[offset + 1] == 0x06);
        }
    }

    std::size_t size() const { return size_; }

    std::uint8_t byte(std::size_t offset) const {
        require_patch(offset < size_);
        return bytes_[payload_ + offset + (offset / block_size + 1) * 2];
    }

    std::uint32_t number(std::size_t offset) const {
        require_patch(offset + 4 <= size_);
        if (offset % block_size <= block_size - 4) return word(bytes_.data() + payload_ + offset + (offset / block_size + 1) * 2);
        std::uint32_t value = 0;
        for (int i = 0; i < 4; ++i) value |= static_cast<std::uint32_t>(byte(offset + i)) << (8 * i);
        return value;
    }

private:
    std::span<const std::uint8_t> bytes_;
    std::size_t size_ = 0;
    std::size_t payload_ = 0;
};

void validate_character(const StoredBundle& bundle, std::size_t offset, std::size_t length, int zoom) {
    require_patch(length >= 2 && length <= 1024 * 1024 && length % 2 == 0 && bundle.byte(offset) == 0xff && bundle.byte(offset+1) == 0xfe);
    const auto event = "on_initial_position_set = {CreateCameraZoomNode(5000.0, 5000.0, " +
        std::to_string(zoom / 10) + "." + std::to_string(zoom % 10) + ");}";
    std::u16string script(length / 2, u'\0');
    for (std::size_t i = 0; i < script.size(); ++i) {
        script[i] = static_cast<char16_t>(bundle.byte(offset+2*i) | (bundle.byte(offset+2*i+1) << 8));
    }
    const std::u16string expected(event.begin(), event.end());
    const auto position = script.find(expected);
    require_patch(position != script.npos && script.find(u"CreateCameraZoomNode", position + expected.size()) == script.npos);
}

std::size_t validate_redirect(const StoredBundle& index, std::string_view overlay, const StoredBundle& bundle, int zoom, bool multi) {
    const auto bundles = index.number(0);
    std::size_t position = 4;
    require_patch(bundles > 1 && bundles <= index.size() / 9);
    for (std::size_t i = 1; i < bundles; ++i) {
        const auto length = index.number(position);
        require_patch(length > 0 && length <= 4096);
        position += 8 + length;
    }
    require_patch(index.number(position) == overlay.size());
    position += 4;
    for (char byte : overlay) require_patch(index.byte(position++) == static_cast<std::uint8_t>(byte));
    require_patch(index.number(position) == bundle.size());
    const auto files = index.number(position + 4);
    position += 8;
    require_patch(files <= (index.size() - position) / record_size);
    std::size_t found = 0;
    bool camera = false;
    for (std::size_t file = 0; file < files; ++file, position += record_size) {
        const auto destination = index.number(position + 8);
        require_patch(destination < bundles);
        if (destination != bundles - 1) continue;
        const auto hash = (static_cast<std::uint64_t>(index.number(position + 4)) << 32) | index.number(position);
        const auto offset = index.number(position + 12);
        const auto length = index.number(position + 16);
        require_patch(length > 0 && offset <= bundle.size() && length <= bundle.size() - offset);
        if (zoom && std::ranges::find(character_hashes, hash) != std::end(character_hashes)) {
            require_patch(!camera);
            validate_character(bundle, offset, length, zoom);
            camera = true;
        }
        ++found;
    }
    require_patch(found > 0 && (multi || found == 1) && (!zoom || camera));
    return found;
}

}

std::size_t validate_resource_patch(std::span<const std::uint8_t> index, std::span<const std::uint8_t> bundle,
                                   std::string_view overlay, int zoom, bool multi) {
    return validate_redirect(StoredBundle(index), overlay, StoredBundle(bundle), zoom, multi);
}

}
