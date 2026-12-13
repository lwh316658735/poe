#pragma once

#include "digit_ocr.hpp"

namespace poe::ocr {

std::array<double, 10> font_scores(const Glyph& glyph);

}
