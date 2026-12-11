#include "host/resource_index_reader.hpp"
#include "win_text.hpp"

#include <chrono>
#include <iostream>

namespace {

using namespace poe;
using namespace std::chrono_literals;
namespace fs = std::filesystem;

void expect(bool condition, const char* reason) {
    if (!condition) throw std::runtime_error(reason);
}

void open(ResourceIndexReader& reader, const fs::path& directory, std::string_view id) {
    const auto name = utf8(directory.native());
    const auto result = reader.command(nullptr, "resources.open", {
        {"mode", "reload"}, {"requestId", id}, {"directory", name}
    }, name);
    expect(result.at("directory") == name, "selected directory did not round trip");
}

void open_bundle(ResourceIndexReader& reader, std::string_view index, std::string_view name) {
    reader.command(nullptr, "resources.bundle", {
        {"requestId", "bundle"}, {"indexId", index}, {"bundle", name}
    }, {});
}

void expect_rejected(const auto& operation, std::string_view reason) {
    try {
        operation();
    } catch (const std::runtime_error& error) {
        expect(std::string_view(error.what()).find(reason) != reason.npos, "unexpected resource rejection");
        return;
    }
    throw std::runtime_error("expected the resource request to fail");
}

Json receive(ResourceIndexReader& reader) {
    Json message;
    const auto stop = std::chrono::steady_clock::now() + 5s;
    do {
        reader.forward([&](auto data, const Json& metadata) {
            message = metadata;
            message["bytes"] = std::string(data.begin(), data.end());
        }, [&](const Json& error) { message = error; });
        if (!message.is_null()) return message;
        std::this_thread::sleep_for(1ms);
    } while (std::chrono::steady_clock::now() < stop);
    throw std::runtime_error("resource index response timed out");
}

void check(const fs::path& scratch) {
    const auto old = scratch / fs::path(u8"旧目录(511)");
    const auto current = scratch / fs::path(u8"新目录(511)");
    fs::create_directories(old / "Bundles2");
    fs::create_directories(current / "Bundles2");
    write_text_file(old / "Bundles2" / "_.index.bin", "old index");
    write_text_file(current / "Bundles2" / "_.index.bin", "new index");

    ResourceIndexReader reader;
    open(reader, old, "normal");
    const auto normal = receive(reader);
    expect(normal.at("requestId") == "normal" && normal.at("bytes") == "old index", "resource data was changed");
    open(reader, scratch / "missing", "missing");
    const auto missing = receive(reader);
    expect(missing.at("event") == "resources.error" && missing.at("data").at("requestId") == "missing" &&
        text(missing.at("data"), "message").find("找不到") != std::string::npos, "missing index was not reported");

    open(reader, old, "canceled");
    reader.command(nullptr, "resources.cancel", {{"requestId", "canceled"}}, {});
    open(reader, old, "superseded");
    open(reader, current, "current");
    const auto latest = receive(reader);
    expect(latest.at("requestId") == "current" && latest.at("bytes") == "new index", "stale index was delivered");
    reader.forward([](auto, const auto&) { throw std::runtime_error("canceled index was delivered"); },
        [](const auto&) { throw std::runtime_error("canceled index reported an error"); });
    const auto bundle = current / "Bundles2" / "nested";
    fs::create_directory(bundle);
    write_text_file(bundle / fs::path(u8"图标.bundle.bin"), "compressed bundle");
    expect_rejected([&] { open_bundle(reader, "superseded", "nested/图标"); }, "索引已切换");
    expect_rejected([&] { open_bundle(reader, "current", "../图标"); }, "路径无效");
    expect_rejected([&] { open_bundle(reader, "current", "E:/图标"); }, "路径无效");
    open_bundle(reader, "current", "nested/图标");
    const auto resource = receive(reader);
    expect(resource.at("kind") == "resources.bundle" && resource.at("bytes") == "compressed bundle",
        "bundle data was not sent");
    open_bundle(reader, "current", "nested/missing");
    expect(text(receive(reader).at("data"), "message").find("找不到资源包") != std::string::npos,
        "missing bundle was not reported");
}

}

int main() {
    const auto scratch = fs::temp_directory_path() / ("poe-resource-index-checks-" +
        std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    struct Cleanup { fs::path path; ~Cleanup() { std::error_code error; fs::remove_all(path, error); } } cleanup{scratch};
    try {
        check(scratch);
        std::cout << "Resource index reader checks passed\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
