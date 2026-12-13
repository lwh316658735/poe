#include "config.hpp"
#include "coordinate_capture.hpp"
#include "host/panel_access.hpp"
#include "ocr_monitor.hpp"
#include "win_text.hpp"

#include <windows.h>

#include <atomic>
#include <chrono>
#include <filesystem>
#include <iostream>

namespace {

using namespace poe;
using namespace poe::ocr;
using namespace std::chrono_literals;
namespace fs = std::filesystem;

void check(bool condition, std::string_view message) {
    if (!condition) throw std::runtime_error(std::string(message));
}

void rejected(auto operation) {
    try { operation(); }
    catch (const std::runtime_error&) { return; }
    throw std::runtime_error("invalid data was accepted");
}

constexpr WindowInfo game{10, true, -300, 100, 1600, 900};
constexpr Rect first{15, 50, 96, 16}, second{1250, 70, 96, 16};
constexpr Pixel light = 0xf1efe4, blue = 0x67c8ff;

// Independent synthetic font with a descending comma and a diagonal slash.
constexpr std::array<int, 7> slash_rows{1, 2, 2, 4, 8, 8, 16};
constexpr std::array<std::array<int, 7>, 12> font{{
    {14,17,19,21,25,17,14}, {4,12,4,4,4,4,14}, {14,17,1,2,4,8,31}, {30,1,1,14,1,1,30},
    {2,6,10,18,31,2,2}, {31,16,16,30,1,1,30}, {14,16,16,30,17,17,14}, {31,1,2,4,8,8,8},
    {14,17,17,14,17,17,14}, {14,17,17,15,1,1,14}, {0,0,0,0,6,4,8}, {0,0,0,0,4,4,4},
}};

Image render(std::string_view label, Pixel color, int frame, int start = 4) {
    Image image{first.width, first.height, {}};
    for (int i = 0; i < image.width * image.height; ++i) {
        const auto pattern = static_cast<Pixel>(i) * 0x509347u + static_cast<Pixel>(frame) * 0x3a6543u;
        image.pixels.push_back((pattern & 0x757575) | 0x080808);
    }
    for (wchar_t ch : wide(label)) {
        const auto& rows = ch == L'/' ? slash_rows : font.at(glyph_keys.find(ch));
        const int y = separator(ch) ? 5 : 3;
        for (int row = 0; row < 7; ++row) {
            for (int col = 0; col < 5; ++col) {
                if (rows[row] & (16 >> col)) image.pixels.at((row + y) * image.width + start + col) = color;
            }
        }
        start += ch == L'，' ? 8 : 7;
    }
    return image;
}

Profile train(Profile profile, std::size_t index, std::string_view label, Pixel color) {
    std::array samples{render(label, color, 1), render(label, color, 2), render(label, color, 3)};
    return calibrate(profile, index, label, samples);
}

Profile trained() {
    Profile profile;
    profile.regions[0] = Region{first, {}};
    profile.regions[1] = Region{second, {}};
    profile = train(profile, 0, "1，234", light);
    check(profile.missing() == "056789", "incorrect missing symbols");
    check(recognize(profile, 0, render("1", light, 1)).value == 1, "partial calibration blocked recognition");
    profile = train(profile, 1, "5，678", blue);
    profile = train(profile, 0, "990", light);
    check(profile.missing().empty(), "shared templates missing");
    return profile;
}

void number_checks() {
    const auto pair = parse_amount("746/2,407");
    check(pair && pair->current == 746 && pair->maximum == 2407, "current and maximum");
    const auto zero = parse_amount("0/2，407");
    check(zero && zero->current == 0 && zero->maximum == 2407, "zero current");
    const auto largest = parse_amount("2,147,483,647/2，147，483，647");
    check(largest && largest->current == largest->maximum, "long grouped pair");
    for (const auto* bad : {"/", "/123", "123/", "0/0", "1/2/3", "2//3", "746/2,40", "7,46/2,407", "2410/2407", "0/2147483648"}) {
        check(!parse_amount(bad), "invalid pair accepted");
    }
    check(parse_integer("0") == 0 && parse_integer("4，582") == 4582 && parse_integer("987") == 987, "valid numbers");
    check(parse_integer("2，147，483，647") == 2147483647 && parse_integer("12345") == 12345, "large numbers");
    check(parse_integer("2,303") == 2303 && parse_integer("2，303") == 2303 && parse_integer("1，234,567") == 1234567,
        "comma variants did not parse");
    for (const auto* bad : {"", "，", "，123", "123，", "1，23", "1234，000", "1，，000", "1，123，4", "1，00，000",
                            "-1", "1/2", "12.3", "A3", "0 ", "2，147，483，648", "3,85", "1，234,56"}) {
        check(!parse_integer(bad), "invalid grouping or overflow");
    }
}

void comma_checks(const Profile& profile) {
    const auto both = train(profile, 0, "2,303", light);
    const auto restored = load_profile(store_profile({}, both), game);
    for (const auto* label : {"2,303", "2，303"}) {
        const auto result = recognize(restored, 0, render(label, light, 75));
        check(result.raw == label && result.value == 2303, "distinct comma shape not recognized");
    }
    auto half = both;
    half.glyphs.erase(L'，');
    check(half.missing().empty() && recognize(half, 0, render("2,303", light, 2)).value == 2303, "ASCII comma alone");
    half.glyphs.erase(L'2');
    check(half.missing() == "2", "comma counted twice");
    const std::array same{render("2，303", light, 1), render("2，303", light, 2), render("2，303", light, 3)};
    const auto identical = calibrate(profile, 0, "2,303", same);
    check(recognize(identical, 0, same[0]).raw == "2,303", "identical punctuation rejected");
    check(recognize(identical, 1, render("2，303", blue, 1)).raw == "2，303", "region preference lost");
}

void reading_checks(const Profile& profile) {
    for (int frame = 0; frame < 36; ++frame) {
        for (const auto* label : {"0", "11", "987", "4，582", "1，000，000", "8，609", "3，856", "1，204"}) {
            const auto i = frame % 2;
            auto image = render(label, i ? blue - 0x030303 : light + 0x030303, frame + 100, 3 + frame % 8);
            image.pixels[image.width + 1] = i ? blue : light;
            const auto result = recognize(profile, i, image);
            check(result.raw == label && result.value == parse_integer(label) && result.score == 1, "dynamic background");
        }
    }
    const auto malformed = recognize(profile, 0, render("1，23", light, 20));
    check(!malformed.value && malformed.status == "格式错误" && malformed.raw == "1，23", "grouping reported as value");
    check(!recognize(profile, 1, render("0", light, 20)).value, "wrong region color");
    check(!recognize(profile, 0, render("", light, 20)).value, "empty image");
    check(!recognize(profile, 0, render("8", light, 20, 0)).value, "clipped digit accepted");
    auto partial = render("8", light, 20);
    std::fill_n(partial.pixels.begin() + 3 * partial.width, 3 * partial.width, 0);
    check(!recognize(profile, 0, partial).value, "partial glyph accepted");
    auto ambiguous = profile;
    ambiguous.glyphs.at('0') = profile.glyphs.at('8');
    check(!recognize(ambiguous, 0, render("8", light, 50)).value, "ambiguous digit accepted");
    rejected([&] { calibrate(profile, 0, "8", std::array{render("8", light, 10), render("6", light, 20), render("8", light, 30)}); });
    rejected([&] { calibrate(profile, 0, "1", std::array{render("0", light, 1), render("0", light, 2), render("0", light, 3)}); });
}

void config_checks(const Profile& profile) {
    const auto dir = fs::temp_directory_path() / ("poe-ocr-" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    check(fs::create_directory(dir), "temporary directory unavailable");
    struct Cleanup { fs::path dir; ~Cleanup() { std::error_code ec; fs::remove_all(dir, ec); } } cleanup{dir};
    write_text_file(dir / fs::path(u8"应用设置.json"), R"({"old_key":"保留"})");
    ConfigStore config(dir);
    const auto& before = config.documents().at("settings");
    check(!before.contains(setting) && load_profile({}, game).missing() == utf8(alphabet), "old settings failed");
    check(before.at(hotkey_setting) == "f4", "default shortcut missing");
    for (const auto& [key, value] : flask::defaults().items()) check(before.at(key) == value, "missing flask default");
    const Json flasks{{"flask_interval_ms", 375}, {"life_flask_key", "5"}, {"mana_flask_key", "3"},
        {"life_flask_percent", nullptr}, {"mana_flask_percent", 28}, {"life_flask_value", 800},
        {"mana_flask_value", 100}, {"life_flask_cooldown_ms", 920}, {"mana_flask_cooldown_ms", 1750}};
    config.update_settings(flasks);
    rejected([&] { config.update_settings({{"mana_flask_key", "6"}}); });
    rejected([&] { config.update_settings({{"flask_interval_ms", 0}}); });
    auto data = store_profile({{"unknown", 17}}, profile);
    config.update_settings({{setting, {{game.resolution(), data}}}, {hotkey_setting, "ctrl+f4"}});
    const ConfigStore restored(dir);
    const auto& settings = restored.documents().at("settings");
    for (const auto& [key, value] : flasks.items()) check(settings.at(key) == value, "lost flask setting");
    const auto& entry = settings.at(setting).at(game.resolution());
    check(settings.at("old_key") == "保留" && entry.at("unknown") == 17, "unknown fields lost");
    const auto loaded = load_profile(entry, game);
    check(settings.at(hotkey_setting) == "ctrl+f4", "configured shortcut lost");
    check(recognize(loaded, 1, render("1，204", blue, 18)).value == 1204, "round trip failed");
    check(entry.at("glyphs").size() == alphabet.size() && !entry.contains("pixels"), "stored sample image");
    data["glyphs"]["8"]["mask"] = "broken";
    rejected([&] { load_profile(data, game); });
    rejected([] { read_rect({{"x", 1599}, {"y", 1}, {"width", 8}, {"height", 8}}, game); });
}

void rectangle_checks() {
    for (const auto height : {6, 26, 29, 128}) {
        const auto rect = read_rect({{"x", 100}, {"y", 200}, {"width", 86}, {"height", height}}, game);
        check(rect.height == height && rect.width == 86, "valid selection changed");
    }
    for (const auto height : {1, 5, 129}) {
        rejected([&] { read_rect({{"x", 100}, {"y", 200}, {"width", 86}, {"height", height}}, game); });
    }
    bool restored = false;
    CoordinateCapture capture([](auto) { return game; }, [](auto target, ScreenPoint point, auto name) {
        check(name.empty() && target.contains(point.x, point.y), "outside client");
        return Json{{"x", point.x - target.x}, {"y", point.y - target.y}, {"resolution", target.resolution()}};
    }, [](auto) {}, [&](bool restore) { restored = restore; });
    const CoordinateCaptureRequest request{"ocr", "1600x900", {}, true};
    capture.start(request);
    const auto result = capture.finish(ScreenPoint{-200, 130}, {}, ScreenPoint{-150, 140});
    check(result.at("x") == 100 && result.at("y") == 30 && result.at("width") == 51 &&
          result.at("height") == 11 && restored, "reverse drag or monitor origin");
    capture.start(request);
    check(capture.finish().at("status") == "cancelled", "cancelled rectangle");
    capture.start(request);
    check(capture.finish(ScreenPoint{-220, 130}, {}, ScreenPoint{1500, 100}).at("status") == "error", "bad anchor");
    rejected([&] { capture.start({"ocr", {}, "item", true}); });
}

// Draw synthetic labels into an offscreen bitmap, independent of the template rasterizer.
Image label_image(std::wstring_view label, const wchar_t* face = L"Arial", int size = 23, int frame = 0,
                  int width = 96, int tracking = 0) {
    Image image{width, 32, {}};
    BITMAPINFO info{};
    info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biWidth = image.width;
    info.bmiHeader.biHeight = -image.height;
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = 32;
    info.bmiHeader.biCompression = BI_RGB;
    void* bits = nullptr;
    std::unique_ptr<HDC__, decltype(&DeleteDC)> dc(CreateCompatibleDC(nullptr), DeleteDC);
    std::unique_ptr<HBITMAP__, decltype(&DeleteObject)> bitmap(
        CreateDIBSection(dc.get(), &info, DIB_RGB_COLORS, &bits, nullptr, 0), DeleteObject);
    std::unique_ptr<HFONT__, decltype(&DeleteObject)> font(CreateFontW(-size, 0, 0, 0, FW_NORMAL, FALSE, FALSE,
        FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH, face),
        DeleteObject);
    check(dc && bitmap && font && bits, "test font unavailable");
    const auto old_bitmap = SelectObject(dc.get(), bitmap.get());
    const auto old_font = SelectObject(dc.get(), font.get());
    auto* pixels = static_cast<Pixel*>(bits);
    const auto count = image.width * image.height;
    for (int i = 0; i < count; ++i) pixels[i] = (i * 0x34725u + frame * 0x345234u) & 0x3f3f3f;
    SetBkMode(dc.get(), TRANSPARENT);
    check(SetTextCharacterExtra(dc.get(), tracking) != static_cast<int>(0x80000000), "test spacing unavailable");
    SetTextColor(dc.get(), RGB(255, 255, 255));
    const auto ok = TextOutW(dc.get(), 6, 1, label.data(), static_cast<int>(label.size())) && GdiFlush();
    SelectObject(dc.get(), old_font);
    SelectObject(dc.get(), old_bitmap);
    check(ok, "test label unavailable");
    image.pixels.assign(pixels, pixels + count);
    return image;
}

Image selection_sample(const Image& source, Rect selection, int offset) {
    const auto area = selection.capture_area(game);
    const int above = selection.y - area.y;
    Image result{area.width, area.height, {}, above, area.height - selection.height - above};
    result.pixels.resize(area.width * area.height);
    for (int row = 0; row < area.height; ++row) {
        const int y = row - above + offset;
        if (y < 0 || y >= source.height) continue;
        std::copy_n(source.pixels.begin() + y * source.width, area.width, result.pixels.begin() + row * area.width);
    }
    return result;
}

void margin_checks() {
    Profile profile;
    const Rect life{100, 500, 171, 25}, mana{1320, 497, 160, 30};
    profile.regions[0] = Region{life, {}};
    profile.regions[1] = Region{mana, {}};
    const auto left = label_image(L"746/2,407", L"Segoe UI", 24, 1, life.width);
    const auto right = label_image(L"104/1,012", L"Segoe UI", 24, 1, mana.width);
    for (const int offset : {3, 5, 7, 9}) {
        auto image = selection_sample(left, life, offset);
        // An unrelated bright stroke in the extra rows must not join the text.
        std::fill_n(image.pixels.begin() + image.width + 145, 10, 0xffffff);
        const auto a = recognize(profile, 0, image);
        const auto b = recognize(profile, 1, selection_sample(right, mana, offset - 3));
        check(a.value == 746 && a.maximum == 2407, "tight first region lost a stroke");
        check(b.value == 104 && b.maximum == 1012, "second region affected by margins");
    }
    const auto top = Rect{0, 1, 95, 25}.capture_area(game);
    const auto bottom = Rect{0, game.height - 25, 95, 25}.capture_area(game);
    check(top.y == 0 && bottom.y + bottom.height == game.height, "read past client boundary");
    check(Rect{0, 10, 95, max_region_height}.capture_area(game).height == max_region_height, "exceeded capture buffer");
    auto outside = selection_sample(left, life, 5);
    std::fill_n(outside.pixels.begin() + outside.above * life.width, life.height * life.width, 0);
    check(!recognize(profile, 0, outside).value, "read text outside the selection");
    // Deliberately cut through the middle of the ink, not through font-dependent top spacing.
    const auto clipped = selection_sample(left, life, vertical_margin + left.height / 2);
    const auto failure = recognize(profile, 0, clipped);
    check(!failure.value && !failure.maximum && !failure.status.empty(), "read clipped image beyond the margin");
}

void pair_checks(const Profile& trained_profile) {
    Profile profile;
    constexpr int width = 192;
    profile.regions[0] = Region{{20, 30, width, 32}, {}};
    const auto draw = [](std::wstring_view text, const wchar_t* face, int frame) {
        return label_image(text, face, 23, frame, width);
    };
    for (const auto* face : {L"Arial", L"Segoe UI", L"Tahoma", L"Microsoft YaHei", L"Verdana"}) {
        for (int frame = 0; frame < 4; ++frame) {
            const auto result = recognize(profile, 0, draw(L"746/2,407", face, frame));
            check(result.raw == "746/2,407" && result.value == 746 && result.maximum == 2407, "automatic pair mismatch");
        }
    }
    for (const auto& [face, size] : {std::pair{L"Arial", 15}, {L"Segoe UI", 15}, {L"Tahoma", 21}, {L"Consolas", 17}}) {
        const auto result = recognize(profile, 0, label_image(L"746/2,407", face, size, 0, width));
        check(result.value == 746 && result.maximum == 2407, "small glyph or punctuation merged");
    }
    for (const auto* invalid : {L"746/", L"/2,407", L"746/2,40", L"1//2", L"7/6", L"1/2/3"}) {
        const auto result = recognize(profile, 0, draw(invalid, L"Arial", 1));
        check(!result.value && !result.maximum, "invalid pair returned a partial value");
    }
    const std::array samples{draw(L"746/2,407", L"Arial", 1), draw(L"746/2,407", L"Arial", 2),
                             draw(L"746/2,407", L"Arial", 3)};
    profile = calibrate(profile, 0, "746/2,407", samples);
    const auto restored = load_profile(store_profile({}, profile), game);
    check(!restored.glyphs.contains(L'/'), "slash should not require a template");
    const auto updated = recognize(restored, 0, draw(L"2,407/2,407", L"Arial", 10));
    check(updated.value == 2407 && updated.maximum == 2407, "digit count changed after calibration");
    const auto existing = recognize(trained_profile, 1, render("0/2，407", blue, 12));
    check(existing.value == 0 && existing.maximum == 2407, "old templates failed on a pair");
    const auto dimmed = recognize(trained_profile, 0, render("746/2，407", light - 0x353535, 15));
    check(dimmed.value == 746 && dimmed.maximum == 2407, "contrast change hid the pair");
}

void spacing_checks(const Profile& trained_profile) {
    Profile profile;
    constexpr int width = 260;
    profile.regions[0] = Region{{20, 30, width, 32}, {}};
    for (const auto* face : {L"Arial", L"Segoe UI", L"Verdana", L"Microsoft YaHei"}) {
        for (int tracking : {2, 4}) {
            for (const auto* label : {L"11/1,012", L"111/1,111", L"1,111/2,407", L"104/1,012", L"746/2,407"}) {
                const auto expected = parse_amount(utf8(label));
                const auto image = label_image(label, face, 17, tracking, width, tracking);
                const auto result = recognize(profile, 0, image);
                check(result.value == expected->current && result.maximum == expected->maximum, "wide pitch rejected digits");
            }
        }
    }
    auto noisy = label_image(L"     104/1,012", L"Segoe UI", 23, 1, width, 2);
    for (int row = 2; row < 6; ++row) {
        for (int col : {2, 225}) std::fill_n(noisy.pixels.begin() + row * width + col, 2, 0xfbfafa);
    }
    const auto clean = recognize(profile, 0, noisy);
    check(clean.value == 104 && clean.maximum == 1012, "detached speck rejected complete label");
    check(recognize(profile, 0, label_image(L"911/1,012", L"Microsoft YaHei", 23, 2, width)).value == 911,
          "off-center narrow digits rejected");
    check(recognize(profile, 0, label_image(L"711/2,407", L"Bahnschrift", 24, 8, width, 2)).value == 711,
          "proportional digit widths rejected");
    const auto touching = recognize(profile, 0, label_image(L"1,859/2,407", L"Tahoma", 17, 2, width));
    check(touching.value == 1859 && touching.maximum == 2407, "comma merged with the following digit");
    const auto hinted = recognize(profile, 0, label_image(L"452/1,012", L"Arial", 19, 0, width, 1));
    check(hinted.value == 452 && hinted.maximum == 1012, "small hinted digit ambiguous");
    const auto decimal = label_image(L"1.234/2,407", L"Consolas", 19, 1, width, 3);
    check(!recognize(profile, 0, decimal).value, "tracking converted decimal point to a comma");
    const auto full_width = label_image(L"1，234/2，407", L"Consolas", 19, 1, width, 3);
    check(recognize(profile, 0, full_width).value == 1234, "wide comma rejected with tracking");
    check(!recognize(profile, 0, label_image(L"7 6/2,407", L"Arial", 19, 1, width)).value,
          "proportional blank accepted as narrow digit spacing");
    // A blank digit cell is a missing digit, even if the remaining text would be a valid low value.
    for (const auto* text : {L"7 6/2,407", L"1 1/1,012", L"1  1", L"1.11/2,407", L"1,11/2,407"}) {
        const auto result = recognize(profile, 0, label_image(text, L"Consolas", 23, 0, width));
        check(!result.value && !result.maximum, "damaged or malformed label accepted");
    }
    auto missing = render("746/2，407", light, 12);
    for (int row = 3; row < 10; ++row) std::fill_n(missing.pixels.begin() + row * first.width + 11, 5, 0);
    check(!recognize(trained_profile, 0, missing).value, "missing calibrated digit triggered a shorter value");
}

void automatic_checks() {
    Profile profile;
    profile.regions[1] = Region{{20, 30, 96, 32}, {}};
    for (const auto* face : {L"Arial", L"Segoe UI", L"Tahoma", L"Microsoft YaHei", L"Verdana"}) {
        for (const auto* label : {L"2,303", L"0", L"987", L"4,561", L"1,204"}) {
            const auto result = recognize(profile, 1, label_image(label, face));
            check(result.value == parse_integer(utf8(label)) && result.raw == utf8(label), "automatic number mismatch");
        }
    }
    check(recognize(profile, 1, label_image(L"2，303", L"Microsoft YaHei")).value == 2303, "full width separator");
    check(recognize(profile, 1, label_image(L"1,204", L"Segoe UI", 21)).value == 1204, "touching digits");
    for (const auto* invalid : {L"1,23", L"123,", L"1.204", L""}) {
        check(!recognize(profile, 1, label_image(invalid, L"Segoe UI", 15)).value, "invalid automatic reading");
    }
    const std::array samples{label_image(L"2,303"), label_image(L"2,303", L"Arial", 23, 1),
                             label_image(L"2,303", L"Arial", 23, 2)};
    profile = calibrate(profile, 1, "2,303", samples);
    check(recognize(profile, 1, label_image(L"1,204")).value == 1204, "unseen digits after partial calibration");
}

struct Fixture {
    Json settings = {{"legacy", 42}};
    Json last;
    std::atomic<bool> foreground{false}, resized{false}, replaced{false}, missing{false}, fail{false};
    std::atomic<int> origin{game.x}, captured{0}, last_x{0};
    std::atomic<int> sends{0};
    std::atomic<bool> low{false}, reject_input{false};
    std::atomic<bool> delay_input{false}, pending_input{false}, cancelled_input{false};
    Monitor monitor{[this] {
        if (missing) return WindowInfo{};
        auto target = game;
        target.foreground = foreground;
        target.x = origin;
        if (resized) target.width += 200;
        if (replaced) ++target.handle;
        return target;
    }, [this](const Json& changes) { settings.update(changes); },
       [this](const Json& value) { last = value; },
       [this](std::string_view key, const WindowInfo& target, std::stop_token stop, flask::Clock::time_point expires) {
           if (reject_input) throw std::runtime_error("模拟输入失败");
           if (delay_input) {
               pending_input = true;
               while (!stop.stop_requested() && flask::Clock::now() < expires) std::this_thread::sleep_for(1ms);
               cancelled_input = stop.stop_requested();
           }
           if (stop.stop_requested() || !target.foreground || expires <= flask::Clock::now()) return false;
           check(key == "1" || key == "2", "unexpected key");
           ++sends;
           return true;
       }, [this] {
        return [this](const WindowInfo& target, Rect rect) {
            ++captured;
            last_x = target.x;
            const bool right = rect.x == second.x;
            if (!right && fail) throw std::runtime_error("模拟采集失败");
            if (low) return render(right ? "104/1，012" : "746/2，407", right ? blue : light, captured);
            return render(right ? "1，204/2，407" : "0", right ? blue : light, captured);
        };
    }};

    Json command(std::string_view method, Json params = Json::object()) {
        params["resolution"] = resized ? "1800x900" : game.resolution();
        return monitor.command(method, params, settings);
    }

    void until(auto done) {
        const auto end = std::chrono::steady_clock::now() + 3s;
        do {
            monitor.poll(settings);
            if (done()) return;
            std::this_thread::sleep_for(5ms);
        } while (std::chrono::steady_clock::now() < end);
        throw std::runtime_error("timed out waiting for OCR: " + last.dump());
    }
};

void monitor_checks(const Profile& profile) {
    Fixture f;
    f.settings[setting][game.resolution()] = store_profile({}, profile);
    f.monitor.toggle(f.settings);
    f.until([&] { return text(f.last, "message").starts_with("已暂停"); });
    check(!f.captured && f.last.at("readings").empty(), "background sampling");
    f.foreground = true;
    f.until([&] { return f.last.at("readings").size() == 2; });
    const auto panel_data = panel::ocr_state(f.last);
    check(panel_data["readings"][0]["value"] == 0 && panel_data["readings"][1]["value"] == 1204, "panel readings");
    check(panel_data["readings"][0]["maximum"].is_null() && panel_data["readings"][1]["maximum"] == 2407,
          "panel maximum lost or applied to the wrong region");
    check(!panel_data["readings"][0].contains("raw") && !panel::allowed("ocr.calibrate", {}), "panel permission");
    f.fail = true;
    f.origin = -800;
    f.until([&] { return f.last_x == -800 && f.last.at("readings")[0].at("value").is_null(); });
    check(f.last.at("readings")[1].at("value") == 1204, "one failure interrupted both regions");
    f.foreground = false;
    f.until([&] { return f.last.at("readings").empty(); });
    f.resized = true;
    f.until([&] { return text(f.last, "message").find(game.resolution()) != std::string::npos; });
    check(f.monitor.active() && f.last.at("mode") == "paused", "resolution change disabled flasks");
    check(f.command("ocr.profile").at("missing") == utf8(alphabet), "wrong resolution calibration reused");
    f.monitor.toggle(f.settings);
    check(f.last.at("readings").empty() && f.last.at("mode") == "idle" && !f.monitor.active(),
          "toggle failed to stop a paused session");
}

void flask_focus_checks(const Profile& profile) {
    Fixture f;
    f.settings[setting][game.resolution()] = store_profile({}, profile);
    f.settings["flask_interval_ms"] = 500;
    f.foreground = f.low = true;
    f.monitor.toggle(f.settings);
    const auto reading = [&] { return f.last.at("readings").size() == 2; };
    f.until(reading);
    const auto before = f.captured.load();
    f.foreground = false;
    f.until([&] { return f.last.at("mode") == "paused"; });
    check(f.monitor.active() && panel::ocr_state(f.last).at("readings").empty(), "background kept readings");
    f.missing = true;
    f.foreground = true;
    f.replaced = true;
    f.missing = false;
    f.until([&] { return text(f.last, "message").find("原 POE") != std::string::npos; });
    f.resized = true;
    f.replaced = false;
    f.until([&] { return text(f.last, "message").find(game.resolution()) != std::string::npos; });
    check(f.captured == before && f.sends == 0, "read or sent to a changed target");
    f.resized = false;
    f.until(reading);
    check(f.last["readings"][0]["action"] == "确认中" && f.sends == 0, "reused confirmations after pause");
    f.until([&] { return f.sends == 2; });
    f.missing = true;
    f.until([&] { return f.last.at("mode") == "paused"; });
    check(f.monitor.active() && f.last.at("readings").empty(), "temporary disappearance stopped flasks");
    f.missing = false;
    f.until(reading);
    check(f.last["readings"][0]["cooldownMs"] > 0, "pause cleared cooldown");
    f.command("ocr.stop");
    check(!f.monitor.active() && !reading(), "manual stop failed after resuming");
}

void flask_monitor_checks(const Profile& profile) {
    Fixture f;
    f.settings[setting][game.resolution()] = store_profile({}, profile);
    f.settings["flask_interval_ms"] = 50;
    f.foreground = f.low = true;
    std::stop_source interrupt;
    f.monitor.toggle(f.settings, interrupt.get_token());
    rejected([&] { f.command("ocr.reset"); });
    f.until([&] {
        const auto& values = f.last.at("readings");
        return values.size() == 2 && values[0].contains("lastSentAt") && values[1].contains("lastSentAt");
    });
    const auto panel_data = panel::ocr_state(f.last);
    const auto& values = panel_data.at("readings");
    check(f.sends == 2 && values[0]["key"] == "1" && values[1]["key"] == "2", "flask key dispatch");
    check(values[0]["percent"] > 30 && values[0]["percent"] < 31 && values[1]["percent"] < 11,
          "panel percent missing");
    check(values[0]["cooldownMs"] > 0 && values[1].contains("lastSentAt"), "panel cooldown missing");
    interrupt.request_stop();
    f.until([&] { return f.last.at("mode") == "idle"; });
    check(f.last.at("readings").empty() && f.sends == 2, "interrupt did not stop monitor");
    f.reject_input = true;
    f.monitor.toggle(f.settings);
    f.until([&] { return f.last.at("mode") == "paused"; });
    check(text(f.last, "message").find("模拟输入失败") != std::string::npos && f.sends == 2 && f.monitor.active(),
          "input failure disabled the monitor or lost the reason");
    f.monitor.stop();
    f.reject_input = false;
    f.settings["flask_interval_ms"] = 5000;
    f.monitor.toggle(f.settings);
    f.until([&] { return f.last.at("readings").size() == 2; });
    check(panel::ocr_state(f.last).at("expiryMs") == 10000, "slow sampling expiry");
    f.foreground = false;
    f.until([&] { return text(f.last, "message").starts_with("已暂停"); });
    check(f.last.at("readings").empty() && f.sends == 2, "foreground loss during long interval");
    f.monitor.stop();
}

void cancel_input_checks(const Profile& profile) {
    for (bool emergency : {false, true}) {
        Fixture f;
        f.settings[setting][game.resolution()] = store_profile({}, profile);
        f.foreground = f.low = f.delay_input = true;
        std::stop_source interrupt;
        f.monitor.toggle(f.settings, interrupt.get_token());
        f.until([&] { return f.pending_input.load(); });
        if (emergency) interrupt.request_stop();
        else f.monitor.toggle(f.settings);
        f.until([&] { return f.cancelled_input && !f.monitor.active(); });
        check(f.sends == 0 && f.last.at("readings").empty(), "stopped input survived cancellation");
    }
}

void calibration_checks() {
    Fixture f;
    f.monitor.toggle(f.settings);
    check(f.last.at("startFailed") && f.last.at("mode") == "idle", "started without a region");
    f.command("ocr.region", {{"index", 0}, {"x", first.x}, {"y", first.y}, {"width", first.width}, {"height", first.height}});
    const auto before = f.settings;
    f.foreground = true;
    f.monitor.toggle(f.settings);
    f.until([&] { return f.last.at("readings").size() == 2; });
    const auto readings = panel::ocr_state(f.last).at("readings");
    check(readings[0]["value"] == 0 && readings[1].is_null(), "single uncalibrated region not displayed");
    f.monitor.stop();
    rejected([&] { f.command("ocr.region", {{"index", 0}, {"x", 10}, {"y", 30}, {"width", 86}, {"height", 1}}); });
    rejected([&] { f.command("ocr.calibrate", {{"index", 0}, {"label", "3,85"}}); });
    check(f.settings == before, "bad input changed profile");
    const Json label{{"index", 0}, {"label", "0"}};
    f.command("ocr.calibrate", label);
    f.monitor.toggle(f.settings);
    check(f.last.at("mode") == "calibrating", "shortcut interrupted calibration");
    f.monitor.stop();
    check(f.settings == before, "cancelled calibration persisted");
    f.foreground = f.fail = true;
    f.command("ocr.calibrate", label);
    f.until([&] { return text(f.last, "mode") == "idle"; });
    check(f.settings == before && f.last.at("message") == "模拟采集失败", "failed calibration saved");
    f.fail = false;
    f.command("ocr.calibrate", label);
    f.until([&] { return text(f.last, "mode") == "idle"; });
    check(f.command("ocr.profile").at("missing") == "123456789，", "calibration did not persist");
    f.monitor.toggle(f.settings);
    f.until([&] { return f.last.at("readings").size() == 2; });
    check(f.last["readings"][0]["value"] == 0 && f.last["readings"][1].is_null(), "partial calibration blocked shortcut");
    f.monitor.stop();
    f.command("ocr.reset");
    const auto summary = f.command("ocr.profile");
    check(summary.at("missing") == utf8(alphabet) && summary["regions"][0]["x"] == first.x &&
          summary["regions"][0]["calibrated"] == false && f.settings.at("legacy") == 42, "reset lost settings");
}

}

int main() {
    try {
        number_checks();
        automatic_checks();
        margin_checks();
        rectangle_checks();
        const auto profile = trained();
        pair_checks(profile);
        spacing_checks(profile);
        reading_checks(profile);
        comma_checks(profile);
        config_checks(profile);
        monitor_checks(profile);
        flask_focus_checks(profile);
        flask_monitor_checks(profile);
        cancel_input_checks(profile);
        calibration_checks();
        std::cout << "OCR checks passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
