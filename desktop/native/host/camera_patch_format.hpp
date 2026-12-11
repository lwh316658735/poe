#pragma once

#include <cstdint>
#include <span>
#include <string_view>

namespace poe {

std::size_t validate_resource_patch(std::span<const std::uint8_t> index, std::span<const std::uint8_t> bundle,
                                   std::string_view overlay, int zoom, bool multi);

}
