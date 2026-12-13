#include "ocr_fonts.hpp"

#include <windows.h>

#include <algorithm>
#include <cmath>
#include <memory>
#include <numeric>

namespace poe::ocr {
namespace {

constexpr int columns = 12, rows = 16;
struct Shape {
    std::array<float, columns * rows> cells{};
    double aspect;
};

void add_pixel(Shape& shape, const Glyph& glyph, int left, int top) {
    for (int j = top / glyph.height; j * glyph.height < top + rows; ++j) {
        const int h = std::min(top + rows, (j + 1) * glyph.height) - std::max(top, j * glyph.height);
        for (int i = left / glyph.width; i * glyph.width < left + columns; ++i) {
            const int w = std::min(left + columns, (i + 1) * glyph.width) - std::max(left, i * glyph.width);
            shape.cells[j * columns + i] += static_cast<float>(w * h);
        }
    }
}

// Accumulate exact pixel coverage instead of sampling at grid centers. Thin
// strokes must survive both shrinking a font and enlarging a small game digit.
Shape normalize(const Glyph& glyph) {
    Shape shape{{}, static_cast<double>(glyph.width) / glyph.height};
    for (int y = 0; y < glyph.height; ++y) {
        for (int x = 0; x < glyph.width; ++x) {
            if (glyph.mask[y * glyph.width + x] == '1') add_pixel(shape, glyph, x * columns, y * rows);
        }
    }
    auto& cells = shape.cells;
    const float length = std::sqrt(std::inner_product(cells.begin(), cells.end(), cells.begin(), 0.f));
    if (length > 0) for (auto& cell : cells) cell /= length;
    return shape;
}

Glyph crop(const GLYPHMETRICS& metrics, std::span<const BYTE> pixels, BYTE threshold) {
    const int w = static_cast<int>(metrics.gmBlackBoxX), h = static_cast<int>(metrics.gmBlackBoxY);
    const int stride = (w + 3) & ~3;
    if (pixels.size() < static_cast<std::size_t>(stride * h)) return {};
    int left = w, right = -1, top = h, bottom = -1;
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            if (pixels[y * stride + x] < threshold) continue;
            left = std::min(left, x);
            right = std::max(right, x);
            top = std::min(top, y);
            bottom = y;
        }
    }
    if (right < left) return {};
    Glyph result{right - left + 1, bottom - top + 1, 0, {}};
    for (int y = top; y <= bottom; ++y) {
        for (int x = left; x <= right; ++x) result.mask += pixels[y * stride + x] >= threshold ? '1' : '0';
    }
    return result;
}

using Reference = std::array<std::vector<Shape>, 10>;

// At small sizes a hinted monochrome glyph can have different stroke positions
// from any threshold of the grayscale outline. GDI pads each row to a DWORD.
void add_monochrome(std::vector<Shape>& examples, HDC dc, unsigned symbol, const MAT2& matrix) {
    GLYPHMETRICS metrics{};
    std::array<BYTE, max_glyph_height * ((max_glyph_width + 31) / 32) * 4> pixels{};
    const auto length = GetGlyphOutlineW(dc, symbol, GGO_BITMAP, &metrics,
                                        static_cast<DWORD>(pixels.size()), pixels.data(), &matrix);
    if (!length || length > pixels.size() || !metrics.gmBlackBoxX || !metrics.gmBlackBoxY ||
        metrics.gmBlackBoxX > max_glyph_width || metrics.gmBlackBoxY > max_glyph_height) return;
    Glyph glyph{static_cast<int>(metrics.gmBlackBoxX), static_cast<int>(metrics.gmBlackBoxY), 0, {}};
    const int stride = ((glyph.width + 31) / 32) * 4;
    if (static_cast<DWORD>(stride * glyph.height) > length) return;
    for (int y = 0; y < glyph.height; ++y) {
        for (int x = 0; x < glyph.width; ++x) {
            glyph.mask += (pixels[y * stride + x / 8] & (0x80 >> (x % 8))) ? '1' : '0';
        }
    }
    examples.push_back(normalize(glyph));
}

void add_face(Reference& reference, HDC dc, const wchar_t* face, int weight, int size) {
    std::unique_ptr<HFONT__, decltype(&DeleteObject)> font(CreateFontW(-size, 0, 0, 0, weight, FALSE, FALSE,
        FALSE, DEFAULT_CHARSET, OUT_TT_ONLY_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH, face),
        DeleteObject);
    if (!font) return;
    const auto previous = SelectObject(dc, font.get());
    if (!previous) return;
    struct Restore { HDC dc; HGDIOBJ previous; ~Restore() { SelectObject(dc, previous); } } restore{dc, previous};
    MAT2 matrix{};
    matrix.eM11.value = matrix.eM22.value = 1;
    std::array<BYTE, max_glyph_height * max_glyph_width> pixels{};
    for (unsigned digit = 0; digit < reference.size(); ++digit) {
        if (size <= 18) add_monochrome(reference[digit], dc, L'0' + digit, matrix);
        GLYPHMETRICS metrics{};
        const auto length = GetGlyphOutlineW(dc, L'0' + digit, GGO_GRAY8_BITMAP, &metrics,
                                            static_cast<DWORD>(pixels.size()), pixels.data(), &matrix);
        if (!length || length > pixels.size() || metrics.gmBlackBoxX > max_glyph_width ||
            metrics.gmBlackBoxY > max_glyph_height) continue;
        // GGO_GRAY8_BITMAP uses 0..64 coverage. Account for both light and heavy antialiasing.
        for (const auto threshold : {24, 44}) {
            const auto glyph = crop(metrics, std::span(pixels).first(length), static_cast<BYTE>(threshold));
            if (glyph.height) reference[digit].push_back(normalize(glyph));
        }
    }
}

Reference make_reference() {
    std::unique_ptr<HDC__, decltype(&DeleteDC)> dc(CreateCompatibleDC(nullptr), DeleteDC);
    if (!dc) throw std::runtime_error("无法初始化数字字体");
    Reference reference;
    for (const auto face : {L"Arial", L"Segoe UI", L"Verdana", L"Tahoma", L"Calibri", L"Consolas",
                            L"Microsoft YaHei", L"Times New Roman", L"SimHei", L"Bahnschrift"}) {
        for (int weight : {FW_NORMAL, FW_BOLD}) {
            // 小字号经过字体微调后，相差一像素也可能改变数字的笔画位置。
            for (int size = 15; size <= 24; ++size) add_face(reference, dc.get(), face, weight, size);
            add_face(reference, dc.get(), face, weight, 30);
        }
    }
    if (std::ranges::any_of(reference, [](const auto& choices) { return choices.empty(); })) {
        throw std::runtime_error("无法读取系统数字字体，请尝试手动校准");
    }
    return reference;
}

}

std::array<double, 10> font_scores(const Glyph& glyph) {
    // Built lazily on the OCR thread. The cache contains no screen data or live GDI handles.
    static const auto reference = make_reference();
    const auto shape = normalize(glyph);
    std::array<double, 10> scores{};
    for (std::size_t digit = 0; digit < scores.size(); ++digit) {
        for (const auto& example : reference[digit]) {
            const double difference = std::abs(example.aspect - shape.aspect);
            if (difference > 0.25) continue;
            const auto dot = std::inner_product(shape.cells.begin(), shape.cells.end(), example.cells.begin(), 0.f);
            scores[digit] = std::max(scores[digit], std::min(1., static_cast<double>(dot)) - difference * 0.3);
        }
    }
    return scores;
}

}
