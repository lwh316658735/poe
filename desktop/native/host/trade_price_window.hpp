#pragma once

#include "browser.hpp"
#include "trade_item_preview.hpp"
#include "trade_price_layout.hpp"

namespace poe {

class TradePriceWindow {
public:
    TradePriceWindow(HINSTANCE instance, const DesktopApp& app, std::function<void()> on_dismiss,
                     std::function<void(const Json&)> on_search, std::function<void()> on_more);
    ~TradePriceWindow();
    void anchor(const TradeItemTarget& target);
    void update(Json state);
    void poll();
    void hide();
    void close();
    bool focused() const;

private:
    static LRESULT CALLBACK procedure(HWND window, UINT message, WPARAM wparam, LPARAM lparam);
    void create();
    HWND game_window() const;
    bool active_context() const;
    void present();
    void place();
    void update_height(const Json& params);
    void preview(const Json& params);
    void receive(const Json& request);
    void dismiss();
    void failed(std::string_view message);

    HINSTANCE instance_;
    const DesktopApp& app_;
    std::function<void()> on_dismiss_;
    std::function<void(const Json&)> on_search_;
    std::function<void()> on_more_;
    TradeItemPreview item_preview_;
    HWND window_ = nullptr;
    std::unique_ptr<Browser> browser_;
    std::optional<TradeItemTarget> target_;
    DWORD game_process_ = 0;
    Json state_;
    std::uint64_t layout_id_ = 0;
    SIZE preferred_size_ = trade_price_loading_size;
    bool registered_ = false;
    bool ready_ = false;
    bool failed_ = false;
};

}
