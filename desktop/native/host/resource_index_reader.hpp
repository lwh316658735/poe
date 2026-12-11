#pragma once

#include "host.hpp"

#include <condition_variable>
#include <functional>
#include <mutex>
#include <span>
#include <thread>
#include <vector>

namespace poe {

std::vector<std::uint8_t> read_game_resource_bundle(const std::filesystem::path& directory, std::string_view name);

class ResourceIndexReader {
public:
    using SendBuffer = std::function<void(std::span<const std::uint8_t>, const Json&)>;
    using SendMessage = std::function<void(const Json&)>;

    Json command(HWND owner, std::string_view method, const Json& params, std::string_view saved_directory);
    void forward(const SendBuffer& send_buffer, const SendMessage& send_message);
    const std::filesystem::path& directory_for(std::string_view index_id) const;

private:
    struct Request {
        std::string id;
        std::filesystem::path directory;
        std::filesystem::path bundle;
        std::stop_token stop;
    };
    struct Result {
        std::string id;
        bool bundle;
        std::vector<std::uint8_t> bytes;
        std::string error;
    };

    void start(std::string id, const std::filesystem::path& directory, std::filesystem::path bundle = {});
    void cancel(std::string_view id);
    void run(std::stop_token stop);

    std::filesystem::path selected_directory_;
    std::string index_id_;
    std::mutex mutex_;
    std::condition_variable_any changed_;
    std::string active_id_;
    std::stop_source active_stop_;
    std::optional<Request> pending_;
    std::optional<Result> result_;
    std::jthread worker_;
};

}
