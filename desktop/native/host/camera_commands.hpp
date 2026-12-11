#pragma once

#include "browser.hpp"
#include "camera_archive.hpp"
#include <chrono>
#include <future>

namespace poe {

class CameraCommands {
public:
    Json command(std::string_view method, const Json& params, const std::filesystem::path& directory, Browser& browser);
    void forward(Browser& browser);

private:
    struct Session {
        std::string id;
        std::string overlay;
        std::filesystem::path directory;
        std::string expected;
        std::chrono::steady_clock::time_point expires;
        int zoom;
        Json profile;
        bool abandoned = false;
    };
    struct Result {
        Json data = nullptr;
        camera_files::Bytes bytes;
        std::string expected;
    };

    void start(std::string id, std::function<Result()> action);
    void reset();
    bool handle_session(std::string_view method, const Json& params, const std::filesystem::path& directory, Browser& browser);

    std::optional<Session> session_;
    Browser::WritableBuffer upload_;
    std::size_t index_size_ = 0;
    std::string request_;
    // The job can read the upload mapping until it completes. Release the mapping on the UI thread.
    std::future<Result> job_;
};

}
