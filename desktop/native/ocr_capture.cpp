#include "ocr_monitor.hpp"

#include <windows.h>

namespace poe::ocr {
namespace {

class ScreenBuffer {
public:
    ScreenBuffer() = default;
    ScreenBuffer(const ScreenBuffer&) = delete;
    ScreenBuffer& operator=(const ScreenBuffer&) = delete;
    ~ScreenBuffer() {
        if (previous_) SelectObject(memory_, previous_);
        if (bitmap_) DeleteObject(bitmap_);
        if (memory_) DeleteDC(memory_);
    }

    Image read(const WindowInfo& game, Rect selection) {
        if (!selection.fits(game) || !game.foreground) throw std::runtime_error("识别区域不可用");
        const int left = game.x + selection.x;
        const auto target = reinterpret_cast<HWND>(game.handle);
        if (!visible(target, left, game.y + selection.y, selection)) throw std::runtime_error("识别区被遮挡");
        auto rect = selection.capture_area(game);
        if (rect.height != selection.height && !visible(target, left, game.y + rect.y, rect)) rect = selection;
        const int top = game.y + rect.y;
        const auto screen = GetDC(nullptr);
        if (!screen) throw std::runtime_error("无法获取屏幕设备");
        struct Release { HDC dc; ~Release() { ReleaseDC(nullptr, dc); } } release{screen};
        if (!previous_) allocate(screen);
        if (!BitBlt(memory_, 0, 0, rect.width, rect.height, screen, left, top, SRCCOPY | CAPTUREBLT) || !GdiFlush()) {
            throw std::runtime_error("读取屏幕区域失败");
        }
        const int above = selection.y - rect.y;
        Image image{rect.width, rect.height, {}, above, rect.height - selection.height - above};
        image.pixels.reserve(rect.width * rect.height);
        for (int row = 0; row < rect.height; ++row) {
            const auto begin = static_cast<const Pixel*>(bits_) + row * max_region_width;
            image.pixels.insert(image.pixels.end(), begin, begin + rect.width);
        }
        return image;
    }

private:
    static bool visible(HWND target, int x, int y, Rect rect) {
        if (GetForegroundWindow() != target) return false;
        for (int dx : {0, rect.width / 2, rect.width - 1}) {
            for (int dy : {0, rect.height / 2, rect.height - 1}) {
                const auto owner = WindowFromPoint({x + dx, y + dy});
                if (!owner || GetAncestor(owner, GA_ROOT) != target) return false;
            }
        }
        return true;
    }

    void allocate(HDC screen) {
        BITMAPINFO info{};
        info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
        info.bmiHeader.biWidth = max_region_width;
        info.bmiHeader.biHeight = -max_region_height;
        info.bmiHeader.biPlanes = 1;
        info.bmiHeader.biBitCount = 32;
        info.bmiHeader.biCompression = BI_RGB;
        if (!memory_) memory_ = CreateCompatibleDC(screen);
        if (!bitmap_) bitmap_ = CreateDIBSection(screen, &info, DIB_RGB_COLORS, &bits_, nullptr, 0);
        if (!memory_ || !bitmap_ || !bits_) throw std::runtime_error("无法分配数字识别缓冲区");
        previous_ = SelectObject(memory_, bitmap_);
        if (!previous_) throw std::runtime_error("无法初始化数字识别缓冲区");
    }

    HDC memory_ = nullptr;
    HBITMAP bitmap_ = nullptr;
    HGDIOBJ previous_ = nullptr;
    void* bits_ = nullptr;
};

}

Capture screen_capture() {
    // Created and released on the same worker thread as the GDI calls.
    return [buffer = std::make_shared<ScreenBuffer>()](const WindowInfo& game, Rect rect) {
        return buffer->read(game, rect);
    };
}

}
