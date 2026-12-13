#include "digit_ocr.hpp"
#include "ocr_fonts.hpp"
#include "win_text.hpp"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <ranges>

namespace poe::ocr {
namespace {

constexpr double minimum_similarity = 0.82, minimum_margin = 0.055;
constexpr double trusted_sample = 0.95;
constexpr int minimum_edge = 24;
constexpr std::size_t max_number_length = 13; // INT_MAX with grouped thousands.
constexpr std::size_t max_symbols = 2 * max_number_length + 1;
constexpr std::size_t max_colors = 8;
struct Line {
    std::vector<Glyph> glyphs;
    int height = 0;
    bool clipped = false;
    std::optional<std::size_t> slash;
    std::array<int, max_symbols> gaps{};
};

bool valid_image(const Image& image, Rect rect) {
    return image.above >= 0 && image.above <= vertical_margin && image.below >= 0 && image.below <= vertical_margin &&
        image.width == rect.width && image.height == rect.height + image.above + image.below &&
        rect.height >= min_region_height &&
        image.width >= min_region_width && image.width <= max_region_width &&
        image.height >= min_region_height && image.height <= max_region_height &&
        image.pixels.size() == static_cast<std::size_t>(image.width * image.height);
}

int channel(Pixel color, int shift) { return (color >> shift) & 255; }

int distance(Pixel a, Pixel b) {
    return std::max({std::abs(channel(a, 0) - channel(b, 0)), std::abs(channel(a, 8) - channel(b, 8)),
                     std::abs(channel(a, 16) - channel(b, 16))});
}

int edge(const Image& image, int i) {
    const auto& pixels = image.pixels;
    const int w = image.width;
    const int x = i % w, y = i / w;
    int result = 0;
    for (const int step : {1, 2}) {
        if (x >= step) result = std::max(result, distance(pixels[i], pixels[i - step]));
        if (x + step < w) result = std::max(result, distance(pixels[i], pixels[i + step]));
        if (y >= step) result = std::max(result, distance(pixels[i], pixels[i - step * w]));
        if (y + step < image.height) result = std::max(result, distance(pixels[i], pixels[i + step * w]));
    }
    return result;
}

struct ColorGroup {
    int count = 0, red = 0, green = 0, blue = 0, contrast = 0;
    void add(Pixel pixel, int difference) {
        ++count;
        red += channel(pixel, 16);
        green += channel(pixel, 8);
        blue += channel(pixel, 0);
        contrast += difference;
    }
    Pixel color() const {
        return static_cast<Pixel>(((red / count) << 16) | ((green / count) << 8) | (blue / count));
    }
};

std::vector<ColorGroup> candidates(std::span<const Image> samples) {
    const auto& first = samples.front();
    std::map<Pixel, ColorGroup> colors;
    for (int i = first.width * first.above; i < first.width * (first.height - first.below); ++i) {
        const auto pixel = first.pixels[i];
        const int contrast = edge(first, i);
        if (contrast < minimum_edge) continue;
        if (std::ranges::any_of(samples, [&](const Image& frame) {
            return distance(pixel, frame.pixels[i]) > minimum_edge;
        })) continue;
        colors[pixel & 0xf0f0f0].add(pixel, contrast);
    }
    std::vector<ColorGroup> groups;
    for (const auto& group : colors | std::views::values) {
        if (group.count >= 3) groups.push_back(group);
    }
    std::ranges::sort(groups, std::greater{}, &ColorGroup::contrast);
    if (groups.size() > max_colors) groups.resize(max_colors);
    return groups;
}

// Only extend strokes touching the selected line. Separate text entirely in
// the guard rows must never contribute an extra digit or set the baseline.
void extend_strokes(std::string& mask, int width, int row, int step, int count) {
    for (int n = 0; n < count; ++n, row += step) {
        const int start = row * width, previous = (row - step) * width;
        for (int x = 0; x < width;) {
            if (mask[start + x] == '0') { ++x; continue; }
            const int left = x;
            while (x < width && mask[start + x] == '1') ++x;
            const auto neighbors = std::string_view(mask).substr(previous, width);
            if (neighbors.find('1', std::max(0, left - 1)) > static_cast<std::size_t>(x)) {
                std::fill(mask.begin() + start + left, mask.begin() + start + x, '0');
            }
        }
    }
}

std::string foreground(const Image& image, Ink ink) {
    std::string mask(image.pixels.size(), '0');
    for (int i = 0; i < image.width * image.height; ++i) {
        const auto diff = distance(image.pixels[i], ink.color);
        if (diff <= ink.tolerance && (diff <= ink.tolerance / 3 || edge(image, i) >= ink.contrast)) mask[i] = '1';
    }
    extend_strokes(mask, image.width, image.above - 1, -1, image.above);
    extend_strokes(mask, image.width, image.height - image.below, 1, image.below);
    return mask;
}

bool has_neighbor(const std::string& mask, int x, int y, int width, int height) {
    for (int row = std::max(y - 1, 0); row <= std::min(y + 1, height - 1); ++row) {
        for (int col = std::max(x - 1, 0); col <= std::min(x + 1, width - 1); ++col) {
            if ((row != y || col != x) && mask[row * width + col] == '1') return true;
        }
    }
    return false;
}

struct Column {
    int top = max_region_height, bottom = -1;
    int joins = 0;
    bool connected_left = false;
};

using Singletons = std::array<bool, max_region_height>;

std::vector<Column> project(std::string& mask, int width, int height, Singletons& isolated) {
    std::vector<Column> columns(width);
    for (int i = 0; i < width * height; ++i) {
        if (mask[i] != '1') continue;
        const int x = i % width, y = i / width;
        if (!has_neighbor(mask, x, y, width, height)) {
            isolated[y] = true;
            mask[i] = '0';
            continue;
        }
        if (x == 0 || y == 0 || x == width - 1 || y == height - 1) return {};
        // Adjacent columns may belong to separate digits even without a blank column.
        if (mask[i - 1] == '1' || mask[i - 1 - width] == '1' || mask[i - 1 + width] == '1') {
            columns[x].connected_left = true;
        }
        if (mask[i - 1] == '1') ++columns[x].joins;
        columns[x].top = std::min(columns[x].top, y);
        columns[x].bottom = std::max(columns[x].bottom, y);
    }
    return columns;
}

// Touching pairs of fixed-size digits sometimes have a one-pixel bridge.
// Only split near the center and require both halves to span the original height.
int split_pair(const std::vector<Column>& columns, int left, int end, int height) {
    const int width = end - left;
    if (height < 6 || width <= height || width >= 2 * height) return end;
    const int center = left + width / 2;
    int cut = center;
    for (int i = center - width / 10; i <= center + width / 10; ++i) {
        if (columns[i].joins < columns[cut].joins) cut = i;
    }
    if (columns[cut].joins * 4 > height) return end;
    const auto spans_height = [&](int begin, int limit) {
        int top = max_region_height, bottom = -1;
        for (int i = begin; i < limit; ++i) {
            top = std::min(top, columns[i].top);
            bottom = std::max(bottom, columns[i].bottom);
        }
        return bottom - top + 1 == height;
    };
    return spans_height(left, cut) && spans_height(cut, end) ? cut : end;
}

// A slash has one narrow stroke moving left from top to bottom. Checking the
// whole stroke keeps a 1 or a 7 from becoming a separator.
bool is_slash(const Glyph& glyph) {
    const int w = glyph.width, h = glyph.height;
    if (h < 6 || w < 2 || w * 5 > h * 4) return false;
    std::array<int, max_glyph_height> center{};
    for (int y = 0; y < h; ++y) {
        const auto row = std::string_view(glyph.mask).substr(y * w, w);
        const auto left = row.find('1'), right = row.rfind('1');
        if (left == row.npos || right - left + 1 > static_cast<std::size_t>((h + 3) / 4) ||
            row.find('0', left) < right) return false;
        center[y] = static_cast<int>(left + right);
    }
    const int span = center[0] - center[h - 1];
    if (span < std::max(2, h / 3)) return false;
    for (int y = 1; y < h - 1; ++y) {
        const double expected = center[0] - static_cast<double>(y * span) / (h - 1);
        if (std::abs(center[y] - expected) > std::max(2.0, h * 0.13)) return false;
    }
    return true;
}

// 小字号逗号可能与左边或右边的数字相接。用已有数字的基线判断下伸笔画，
// 只在连接极细且一侧是数字、另一侧是短笔画时切开。
bool comma_boundary(const Column& next, int top, int bottom, int height, int baseline) {
    if (height < 6 || next.joins > 1) return false;
    const auto tail = [&](int first, int last) {
        return last > baseline + 1 && first >= baseline - height / 4 && last - first < (height + 1) / 2;
    };
    if (bottom == baseline && bottom - top + 1 >= height - 1) return tail(next.top, next.bottom);
    return tail(top, bottom) && next.top < baseline - height / 2;
}

// 只去掉远离整行两端的小亮点。行内碎片、基线附近的点和逗号都必须参与校验。
void trim_detached_marks(Line& line) {
    const auto detached = [&](std::size_t index, int gap) {
        const auto& glyph = line.glyphs[index];
        const int top = glyph.bottom - glyph.height + 1;
        return gap > line.height && glyph.width * 3 <= line.height && glyph.height * 3 <= line.height + 1 &&
               (glyph.bottom * 3 < -line.height || top * 3 > line.height);
    };
    std::size_t first = 0, end = line.glyphs.size();
    while (first + 1 < end && detached(first, line.gaps[first])) ++first;
    while (first + 1 < end && detached(end - 1, line.gaps[end - 2])) --end;
    if (first == 0 && end == line.glyphs.size()) return;
    line.glyphs.resize(end);
    if (first) {
        line.glyphs.erase(line.glyphs.begin(), line.glyphs.begin() + first);
        std::move(line.gaps.begin() + first, line.gaps.begin() + end, line.gaps.begin());
        if (line.slash) *line.slash -= first;
    }
    line.gaps[line.glyphs.size() - 1] = 0;
}

Line segment(const Image& image, Ink ink) {
    auto mask = foreground(image, ink);
    Singletons isolated{};
    const auto columns = project(mask, image.width, image.height, isolated);
    Line result;
    if (columns.empty()) {
        result.clipped = true;
        return result;
    }
    int baseline = 0, previous_end = 0;
    for (int x = 0; x < static_cast<int>(columns.size());) {
        if (columns[x].bottom < 0) { ++x; continue; }
        const int left = x;
        int top = image.height, bottom = -1;
        while (x < image.width && (x == left || columns[x].connected_left)) {
            if (x > left && comma_boundary(columns[x], top, bottom, result.height, baseline)) break;
            top = std::min(top, columns[x].top);
            bottom = std::max(bottom, columns[x++].bottom);
        }
        const int h = bottom - top + 1;
        x = split_pair(columns, left, x, h);
        const int w = x - left;
        if (w > max_glyph_width || h > max_glyph_height || result.glyphs.size() == max_symbols) return {};
        if (!result.glyphs.empty()) result.gaps[result.glyphs.size() - 1] = left - previous_end;
        previous_end = x;
        Glyph glyph{w, h, bottom, {}};
        for (int row = top; row <= bottom; ++row) glyph.mask.append(mask, row * image.width + left, w);
        // The slash can extend past both ends of a digit. It must not set the baseline.
        if (h * 4 >= result.height * 3 && is_slash(glyph)) {
            if (result.slash) return {};
            result.slash = result.glyphs.size();
        } else if (h > result.height) {
            result.height = h;
            baseline = bottom;
        }
        result.glyphs.push_back(std::move(glyph));
    }
    // A single bright pixel at the baseline could be punctuation. Dropping it
    // silently could change a decimal or malformed group into a valid integer.
    if (isolated[baseline]) return {};
    for (auto& glyph : result.glyphs) glyph.bottom -= baseline;
    if (result.slash) {
        const auto& slash = result.glyphs[*result.slash];
        if (slash.height * 4 < result.height * 3 || slash.height * 2 > result.height * 3 ||
            slash.bottom < -1 || slash.bottom * 2 > result.height) return {};
    }
    trim_detached_marks(result);
    return result;
}

int intersection(const Glyph& a, const Glyph& b, int dx, int dy) {
    int hits = 0;
    for (int y = std::max(0, -dy); y < std::min(a.height, b.height - dy); ++y) {
        for (int x = std::max(0, -dx); x < std::min(a.width, b.width - dx); ++x) {
            if (a.mask[y * a.width + x] == '1' && b.mask[(y + dy) * b.width + x + dx] == '1') ++hits;
        }
    }
    return hits;
}

double similarity(const Glyph& a, const Glyph& b) {
    if (std::abs(a.width - b.width) > 1 || std::abs(a.height - b.height) > 1 ||
        std::abs(a.bottom - b.bottom) > 1) return 0;
    const auto area = std::ranges::count(a.mask, '1') + std::ranges::count(b.mask, '1');
    int best = 0;
    for (int dy = -1; dy <= 1; ++dy) {
        for (int dx = -1; dx <= 1; ++dx) best = std::max(best, intersection(a, b, dx, dy));
    }
    return area ? 2.0 * best / static_cast<double>(area) : 0;
}

struct Match {
    wchar_t symbol = 0;
    double best = 0, second = 0;
    bool reliable() const { return best >= minimum_similarity && best - second >= minimum_margin; }
    void consider(wchar_t candidate, double score) {
        if (score > best) {
            second = best;
            best = score;
            symbol = candidate;
        } else second = std::max(score, second);
    }
};

Match match_samples(const Profile& profile, const Glyph& glyph, wchar_t preferred_comma) {
    Match result, comma;
    for (const auto& [symbol, example] : profile.glyphs) {
        const double score = similarity(glyph, example);
        if (!separator(symbol)) result.consider(symbol, score);
        else if (score > comma.best || (score == comma.best && symbol == preferred_comma)) {
            comma.symbol = symbol;
            comma.best = score;
        }
    }
    result.consider(comma.symbol, comma.best);
    return result;
}

Match match_digit(const Profile& profile, const Line& line, std::size_t index, wchar_t preferred_comma) {
    const auto& glyph = line.glyphs[index];
    const int height = line.height;
    const auto sample = match_samples(profile, glyph, preferred_comma);
    if (sample.best >= trusted_sample) return sample;
    if (height < 6) return {};
    // Full-width punctuation can sit exactly on the baseline with a wide trailing space.
    // 全角逗号靠近左侧数字。仅仅加宽整行字距不能把小数点变成逗号。
    const bool wide_gap = index > 0 && line.gaps[index] * 3 >= height * 2 &&
        (line.gaps[index] - line.gaps[index - 1]) * 3 >= height;
    const bool comma = glyph.bottom > 0 || (wide_gap && glyph.bottom >= -1 && glyph.height > glyph.width);
    if (comma && glyph.height <= (height + 1) / 2 && glyph.bottom * 2 <= height &&
        glyph.height >= 2 && glyph.width <= glyph.height) {
        return {preferred_comma ? preferred_comma : (wide_gap ? L'，' : L','), 1, 0};
    }
    if (height - glyph.height > 2 || std::abs(glyph.bottom) > 1 || glyph.width > glyph.height) return {};
    const auto scores = font_scores(glyph);
    Match result;
    for (std::size_t i = 0; i < scores.size(); ++i) result.consider(static_cast<wchar_t>(L'0' + i), scores[i]);
    if (sample.reliable() && sample.symbol == result.symbol) return sample;
    return result;
}

bool learn(Profile& profile, std::wstring_view label, const Line& line) {
    if (line.glyphs.size() != label.size()) return false;
    const auto height = line.height;
    if (height < 4) return false;
    for (std::size_t i = 0; i < label.size(); ++i) {
        if ((label[i] == L'/') != (line.slash == i)) return false;
        if (line.slash == i) continue;
        const auto& glyph = line.glyphs[i];
        if (separator(label[i])) {
            if (glyph.height * 4 > height * 3 || glyph.bottom < -1) return false;
        } else if (height - glyph.height > 2 || std::abs(glyph.bottom) > 1) return false;
        profile.glyphs.try_emplace(label[i], glyph);
    }
    return true;
}

// 等宽数字中的 1 笔画很窄，空白列数不能代表字距。用斜杠两侧的相邻
// 数字估计中心间距，跳过标点，并用偏小的中位数防止漏字把估计值拉高。
bool consistent_spacing(const Line& line, std::wstring_view symbols) {
    std::array<double, max_symbols> pitches{};
    std::size_t count = 0;
    int widest_gap = 0;
    const auto digit = [](wchar_t c) { return c >= L'0' && c <= L'9'; };
    for (std::size_t i = 1; i < symbols.size(); ++i) {
        if (!digit(symbols[i - 1]) || !digit(symbols[i])) continue;
        const int gap = line.gaps[i - 1];
        widest_gap = std::max(widest_gap, gap);
        pitches[count++] = gap + (line.glyphs[i - 1].width + line.glyphs[i].width) * 0.5;
    }
    // 比例字体中的窄字会让中心距缩短。没有明显空白时无需推断是否漏字。
    if (widest_gap * 3 <= line.height) return true;
    // 只有一对数字时，没有其他字距可以佐证。只给像素取整留出余量。
    constexpr double rounding = 1.0;
    if (count == 1) return pitches[0] <= line.height + rounding;
    std::sort(pitches.begin(), pitches.begin() + count);
    const double typical = pitches[(count - 1) / 2], widest = pitches[count - 1];
    // 抗锯齿边缘和偏心笔画会产生少量偏差，但缺一格会造成明显跳变。
    return widest <= line.height * 1.25 + rounding &&
           widest - typical <= std::max(3.0, typical / 4) &&
           widest - pitches[0] <= std::max(3.5, typical / 3);
}

Reading decode(const Profile& profile, const Line& line, wchar_t preferred_comma, bool automatic = false) {
    if (line.clipped) return {"字符贴边，请扩大框选", {}, {}, {}};
    if (line.glyphs.empty()) return {"未识别到完整数字", {}, {}, {}};
    std::wstring symbols;
    double score = 1;
    for (std::size_t i = 0; i < line.glyphs.size(); ++i) {
        if (line.slash == i) {
            symbols.push_back(L'/');
            continue;
        }
        const auto found = automatic ? match_digit(profile, line, i, preferred_comma)
                                     : match_samples(profile, line.glyphs[i], preferred_comma);
        score = std::min(score, found.best);
        if (!found.reliable()) return {"第" + std::to_string(i + 1) + "个字符不清", {}, {}, score};
        symbols.push_back(found.symbol);
    }
    if (!consistent_spacing(line, symbols)) return {"字符间距异常", {}, {}, {}};
    const auto raw = utf8(symbols);
    const auto amount = parse_amount(raw);
    if (!amount) return {"格式错误", raw, {}, score};
    return {"正常", raw, amount->current, score, amount->maximum};
}

std::vector<Ink> reading_inks(const Image& image, const std::optional<Ink>& calibrated) {
    std::vector<Ink> inks;
    if (calibrated) inks.push_back(*calibrated);
    const auto add_variants = [&](Ink ink) {
        for (int tolerance : {68, 44, 96, 24}) {
            if (calibrated && tolerance == calibrated->tolerance) continue;
            ink.tolerance = tolerance;
            inks.push_back(ink);
        }
    };
    if (calibrated) {
        // Antialiasing at digit edges changes with the scenery behind them.
        // Keep the selected region's color and try other thresholds if needed.
        add_variants(*calibrated);
    } else {
        for (const auto& group : candidates(std::span(&image, 1))) {
            add_variants({group.color(), 0, std::max(minimum_edge, group.contrast / group.count / 4)});
        }
    }
    return inks;
}

Reading read_line(const Profile& profile, const Image& image, const std::optional<Ink>& calibrated) {
    Reading best{"未识别到完整数字", {}, {}, {}};
    const bool automatic = !calibrated || !profile.missing().empty();
    bool saw_slash = false;
    std::size_t evidence = 0;
    for (const auto& ink : reading_inks(image, calibrated)) {
        const auto line = segment(image, ink);
        saw_slash |= line.slash.has_value();
        auto result = decode(profile, line, ink.preferred_comma, automatic);
        if (!result.value) {
            if (!result.raw.empty()) return result;
            const auto quality = line.glyphs.size() + (line.slash ? max_symbols : 0) + (line.clipped ? 1 : 0);
            if (!best.value && quality > evidence) {
                best = std::move(result);
                evidence = quality;
            }
            continue;
        }
        if (calibrated && calibrated->tolerance == ink.tolerance) return result;
        if (best.value && (result.value != best.value || result.maximum != best.maximum)) {
            return {"字形不确定", {}, {}, {}};
        }
        if (!best.value || result.score > best.score) best = std::move(result);
    }
    if (saw_slash && best.value && !best.maximum) return {"未识别到完整数值", {}, {}, {}};
    return best;
}

double verify(const Profile& profile, Ink ink, std::wstring_view label, std::span<const Image> samples) {
    double score = 1;
    for (const auto& sample : samples) {
        const auto result = decode(profile, segment(sample, ink), ink.preferred_comma);
        if (!result.value || !std::ranges::equal(wide(result.raw), label, [](wchar_t a, wchar_t b) {
            return a == b || (separator(a) && separator(b));
        })) return 0;
        score = std::min(score, *result.score);
    }
    return score;
}

}

bool Rect::fits(const WindowInfo& game) const {
    return game.available() && x >= 0 && y >= 0 && width >= min_region_width && height >= min_region_height &&
        width <= max_region_width && height <= max_region_height &&
        x <= game.width - width && y <= game.height - height;
}

Rect Rect::capture_area(const WindowInfo& game) const {
    if (!fits(game)) throw std::runtime_error("识别区域超出游戏窗口");
    const int margin = std::min(vertical_margin, (max_region_height - height) / 2);
    const int above = std::min(margin, y);
    const int below = std::min(margin, game.height - y - height);
    return {x, y - above, width, height + above + below};
}

std::string Profile::missing() const {
    std::wstring result;
    for (wchar_t ch : alphabet) {
        if (separator(ch) && glyphs.contains(L',')) continue;
        if (!glyphs.contains(ch)) result.push_back(ch);
    }
    return utf8(result);
}

std::optional<int> parse_integer(std::string_view label) {
    if (label.empty() || label.size() > max_number_length * 3) return {};
    const auto symbols = wide(label);
    if (symbols.size() > max_number_length) return {};
    std::string digits;
    int group = 0;
    bool grouped = false;
    for (const wchar_t ch : symbols) {
        if (separator(ch)) {
            if (group == 0 || group > 3 || (grouped && group != 3)) return {};
            grouped = true;
            group = 0;
        } else if (ch >= L'0' && ch <= L'9') {
            digits += static_cast<char>(ch);
            ++group;
        } else return {};
    }
    if (grouped && group != 3) return {};
    int value = 0;
    if (std::from_chars(digits.data(), digits.data() + digits.size(), value).ec != std::errc{}) return {};
    return value;
}

std::optional<Amount> parse_amount(std::string_view label) {
    const auto slash = label.find('/');
    const auto current = parse_integer(label.substr(0, slash));
    if (!current) return {};
    if (slash == label.npos) return Amount{*current, {}};
    const auto maximum = parse_integer(label.substr(slash + 1));
    if (!maximum || *maximum == 0 || *current > *maximum) return {};
    return Amount{*current, maximum};
}

Profile calibrate(Profile profile, std::size_t index, std::string_view label, std::span<const Image> samples) {
    if (!parse_amount(label)) throw std::runtime_error("请输入整数或当前值/上限，例如 746/2,407");
    const auto symbols = wide(label);
    const auto& region = profile.regions.at(index);
    if (!region || samples.size() != sample_count || !std::ranges::all_of(samples, [&](const Image& image) {
        return valid_image(image, region->bounds) && image.above == samples.front().above && image.below == samples.front().below;
    })) throw std::runtime_error("校准样本尺寸不符");
    const auto comma = std::ranges::find_if(symbols, separator);
    const auto preferred = comma != symbols.end() ? *comma : region->ink.value_or(Ink{}).preferred_comma;
    std::optional<Profile> best;
    double best_score = 0;
    for (const auto& group : candidates(samples)) {
        const int contrast = std::max(minimum_edge, group.contrast / group.count / 4);
        for (const int tolerance : {44, 24, 68}) {
            const Ink ink{group.color(), tolerance, contrast, preferred};
            auto trial = profile;
            if (!learn(trial, symbols, segment(samples.front(), ink))) continue;
            const double score = verify(trial, ink, symbols, samples);
            if (score <= best_score) continue;
            trial.regions[index]->ink = ink;
            best_score = score;
            best = std::move(trial);
        }
    }
    if (!best) throw std::runtime_error("校准失败，请确认数字稳定、原文一致，且四周有留白、无其他文字");
    return std::move(*best);
}

Reading recognize(const Profile& profile, std::size_t index, const Image& image) {
    const auto& region = profile.regions.at(index);
    if (!region) return {"未框选", {}, {}, {}};
    if (!valid_image(image, region->bounds)) return {"采集尺寸不符", {}, {}, {}};
    return read_line(profile, image, region->ink);
}

}
