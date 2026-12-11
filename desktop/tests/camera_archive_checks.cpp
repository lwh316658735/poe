#include "host/camera_archive.hpp"
#include "win_text.hpp"

#include <chrono>
#include <iostream>

namespace {

namespace fs = std::filesystem;
using poe::CameraArchive;
using namespace poe::camera_files;
constexpr std::string_view overlay_a = "poedesktop_camera_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
constexpr std::string_view overlay_b = "poedesktop_camera_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";

void expect(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

void rejected(const auto& action, std::string_view message) {
    try { action(); }
    catch (const std::exception& error) {
        expect(std::string_view(error.what()).find(message) != std::string_view::npos, error.what());
        return;
    }
    throw std::runtime_error("expected operation to be rejected");
}

void append(Bytes& data, std::uint32_t word) {
    for (int i = 0; i < 4; ++i) data.push_back(static_cast<std::uint8_t>(word >> (8 * i)));
}

Bytes packed(const Bytes& data) {
    const auto size = static_cast<std::uint32_t>(data.size());
    Bytes bytes;
    for (const auto word : {size, size + 2, 52u, 12u, 1u, size, 0u, size + 2, 0u, 1u, 262144u,
                            0u, 0u, 0u, 0u, size + 2}) append(bytes, word);
    bytes.insert(bytes.end(), {0xcc, 0x06});
    bytes.insert(bytes.end(), data.begin(), data.end());
    return bytes;
}

struct Patch { Bytes index; Bytes bundle; };

Patch fixture(std::string_view overlay, std::string_view multiplier) {
    const auto event = "on_initial_position_set = {CreateCameraZoomNode(5000.0, 5000.0, " + std::string(multiplier) + ");}";
    Bytes asset{0xff, 0xfe};
    for (const auto byte : event) asset.insert(asset.end(), {static_cast<std::uint8_t>(byte), 0});
    const auto size = static_cast<std::uint32_t>(asset.size());
    Bytes index;
    append(index, 2);
    append(index, 1);
    index.push_back('b');
    append(index, 100);
    append(index, static_cast<std::uint32_t>(overlay.size()));
    index.insert(index.end(), overlay.begin(), overlay.end());
    for (auto word : {size, 1u, 0x6abc47dau, 0x1308246au, 1u, 0u, size}) append(index, word);
    return {packed(index), packed(asset)};
}

Bytes contents(const fs::path& file) {
    return read(poe::camera_files::open(file).get(), max_index_size);
}

void check_round_trip(const fs::path& root) {
    const Bytes original{1, 2, 3, 4};
    const auto index = root / "Bundles2" / "_.index.bin";
    const auto backed_up = root / ".poe-desktop-camera" / "original.index.bin";
    write(index, original);
    bool game_running = true;
    const CameraArchive archive(root, [&] { if (game_running) throw std::runtime_error("test game running"); });
    expect(archive.status().state == "original", "expected stock client");
    rejected([&] { archive.prepare(); }, "test game running");
    game_running = false;
    const auto initial = archive.prepare();
    const auto a = fixture(overlay_a, "2.4");
    rejected([&] { archive.apply(initial.expected, overlay_a, 24, a.bundle, a.index); }, "校验失败");
    expect(contents(index) == original, "bad patch overwrote the index");
    archive.apply(initial.expected, overlay_a, 24, a.index, a.bundle);
    const auto record = root / ".poe-desktop-camera" / "state.json";
    auto version_one = nlohmann::json::parse(contents(record));
    version_one.at("current").erase("profile");
    version_one.at("current").erase("files");
    const auto serialized = version_one.dump();
    write(record, {reinterpret_cast<const std::uint8_t*>(serialized.data()), serialized.size()});
    expect(archive.status().zoom == 24 && contents(backed_up) == original, "first patch did not preserve baseline");
    expect(archive.prepare().index == original, "repeat application did not return baseline");

    const auto b = fixture(overlay_b, "10.0");
    rejected([&] { archive.apply(initial.expected, overlay_b, 100, b.index, b.bundle); }, "索引已变化");
    archive.apply(archive.prepare().expected, overlay_b, 100, b.index, b.bundle);
    expect(archive.status().zoom == 100 && contents(backed_up) == original, "second patch did not preserve baseline");
    expect(!fs::exists(root / "Bundles2" / (std::string(overlay_a) + ".bundle.bin")), "superseded overlay was left behind");

    game_running = true;
    rejected([&] { archive.restore(); }, "test game running");
    game_running = false;
    write(index, Bytes{9, 8, 7});
    expect(archive.status().state == "changed", "outside update was not detected");
    rejected([&] { archive.restore(); }, "索引已变化");
    expect(contents(index) == Bytes({9, 8, 7}), "outside update was overwritten");
    write(index, b.index);
    archive.restore();
    expect(archive.status().state == "original" && contents(index) == original, "restore was not byte-for-byte");
}

void check_recovery(const fs::path& root) {
    const auto bundles = root / "Bundles2";
    const auto index = bundles / "_.index.bin";
    const auto overlay = bundles / (std::string(overlay_a) + ".bundle.bin");
    const Bytes original{1, 2, 3, 4};
    write(index, original);
    int checks = 0;
    bool interrupt = false;
    const CameraArchive archive(root, [&] {
        if (interrupt && ++checks == 2) throw std::runtime_error("simulated interruption");
    });
    const auto patch = fixture(overlay_a, "2.4");
    const auto apply = [&] {
        checks = 0;
        rejected([&] { archive.apply(digest(original), overlay_a, 24, patch.index, patch.bundle); }, "simulated interruption");
        expect(fs::exists(overlay) && contents(index) == original, "interruption missed the publication boundary");
    };
    archive.prepare();
    interrupt = true;
    apply();
    interrupt = false;
    expect(archive.status().state == "original" && !fs::exists(overlay), "unpublished transaction was not rolled back");

    interrupt = true;
    apply();
    interrupt = false;
    publish(root / ".poe-desktop-camera" / "index.stage", index, true);
    expect(archive.status().zoom == 24 && fs::exists(overlay), "published transaction was not recovered");
    archive.restore();
    expect(contents(index) == original && !fs::exists(overlay), "recovered transaction could not be restored");
}

int run_copy(int argc, wchar_t** argv) {
    const fs::path root = fs::canonical(argv[2]);
    expect(root.filename().native().starts_with(L"poe-camera-copy-") &&
        fs::equivalent(root.parent_path(), fs::temp_directory_path()), "the camera checks require a temporary copy");
    const CameraArchive archive(root, [] {});
    if (std::wstring_view(argv[1]) == L"--apply-copy" && (argc == 7 || argc == 8)) {
        const auto prepared = archive.prepare();
        const auto profile = argc == 8 ? nlohmann::json::parse(poe::utf8(argv[7])) : nlohmann::json(nullptr);
        const auto version = archive.apply(prepared.expected, poe::utf8(argv[3]), std::stoi(argv[4]),
            contents(argv[5]), contents(argv[6]), profile);
        const auto status = archive.status();
        expect(version.state == "applied" && status.profile == profile && status.files == version.files, "copy apply failed");
        return 0;
    }
    if (std::wstring_view(argv[1]) == L"--restore-copy" && argc == 3) {
        expect(archive.restore().state == "original", "copy restore failed");
        return 0;
    }
    throw std::runtime_error("invalid camera checks arguments");
}

}

int wmain(int argc, wchar_t** argv) {
    try {
        if (argc >= 3) return run_copy(argc, argv);
        const auto root = fs::temp_directory_path() / ("poe-camera-checks-" +
            std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
        struct Cleanup { fs::path path; ~Cleanup() { std::error_code error; fs::remove_all(path, error); } } cleanup{root};
        fs::create_directories(root / "round-trip" / "Bundles2");
        fs::create_directories(root / "recovery" / "Bundles2");
        check_round_trip(root / "round-trip");
        check_recovery(root / "recovery");
        std::cout << "Camera archive checks passed\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
