set(POE_WEBVIEW2_SDK "" CACHE PATH "Directory containing the extracted Microsoft.Web.WebView2 NuGet package")
if(NOT POE_WEBVIEW2_SDK)
    set(package "${CMAKE_BINARY_DIR}/webview2.zip")
    set(POE_WEBVIEW2_SDK "${CMAKE_BINARY_DIR}/webview2-sdk")
    if(NOT EXISTS "${POE_WEBVIEW2_SDK}/build/native/include/WebView2.h")
        file(DOWNLOAD
            https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4370.26/microsoft.web.webview2.1.0.4370.26.nupkg
            "${package}"
            EXPECTED_HASH SHA256=1c0dacac84b70109b3fd42f90c53a0ba942abc3a87590d7a4e0ccd86e4a06cf4
            TLS_VERIFY ON
        )
        file(ARCHIVE_EXTRACT INPUT "${package}" DESTINATION "${POE_WEBVIEW2_SDK}")
    endif()
endif()

enable_language(RC)
get_filename_component(POE_ICON "${PROJECT_SOURCE_DIR}/../game.ico" ABSOLUTE)
set(POE_MANIFEST "${CMAKE_CURRENT_SOURCE_DIR}/PoeDesktop.manifest")
configure_file(app.rc.in "${CMAKE_CURRENT_BINARY_DIR}/app.rc" @ONLY)
set_property(SOURCE "${CMAKE_CURRENT_BINARY_DIR}/app.rc" APPEND PROPERTY OBJECT_DEPENDS "${POE_MANIFEST}")
add_executable(PoeDesktop WIN32
    ../main.cpp browser.cpp coordinate_overlay.cpp file_dialogs.cpp hotkeys.cpp main_window_layout.cpp shell.cpp tray.cpp
    resource_index_reader.cpp camera_commands.cpp camera_archive.cpp camera_files.cpp camera_patch_format.cpp
    trade_auth.cpp trade_auth_windows.cpp trade_http.cpp trade_item.cpp trade_item_catalog.cpp trade_item_preview.cpp
    trade_login.cpp trade_lookup.cpp trade_market.cpp trade_price_window.cpp
    "${CMAKE_CURRENT_BINARY_DIR}/app.rc"
)
target_include_directories(PoeDesktop SYSTEM PRIVATE "${POE_WEBVIEW2_SDK}/build/native/include")
target_link_libraries(PoeDesktop PRIVATE poe_core ole32 uuid shell32 user32 gdi32 dwmapi advapi32 winhttp)
if(BUILD_TESTING)
    add_executable(poe_resource_index_checks ../../tests/resource_index_checks.cpp file_dialogs.cpp resource_index_reader.cpp)
    target_link_libraries(poe_resource_index_checks PRIVATE poe_core ole32 uuid)
    add_test(NAME poe_resource_index_checks COMMAND poe_resource_index_checks)
    add_executable(poe_camera_archive_checks ../../tests/camera_archive_checks.cpp
        camera_archive.cpp camera_files.cpp camera_patch_format.cpp)
    target_link_libraries(poe_camera_archive_checks PRIVATE poe_core advapi32)
    if(MINGW)
        target_link_options(poe_camera_archive_checks PRIVATE -municode)
    endif()
    add_test(NAME poe_camera_archive_checks COMMAND poe_camera_archive_checks)
    add_executable(poe_trade_auth_checks ../../tests/trade_auth_checks.cpp trade_auth.cpp)
    target_link_libraries(poe_trade_auth_checks PRIVATE poe_core)
    add_test(NAME poe_trade_auth_checks COMMAND poe_trade_auth_checks)
    add_executable(poe_trade_checks
        ../../tests/trade_checks.cpp ../../tests/trade_gem_checks.cpp
        ../../tests/trade_name_checks.cpp ../../tests/trade_window_checks.cpp
        ../../tests/trade_fracture_checks.cpp ../../tests/map_analysis_checks.cpp
        hotkeys.cpp trade_item.cpp trade_item_catalog.cpp trade_lookup.cpp trade_market.cpp
    )
    target_link_libraries(poe_trade_checks PRIVATE poe_core)
    add_test(NAME poe_trade_checks COMMAND poe_trade_checks)
endif()
if(MSVC)
    # The application resource already embeds its UAC manifest.
    target_link_options(PoeDesktop PRIVATE /MANIFEST:NO)
endif()
if(MINGW)
    target_link_options(PoeDesktop PRIVATE -municode)
endif()
add_custom_command(TARGET PoeDesktop POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
        "${POE_WEBVIEW2_SDK}/runtimes/win-x64/native/WebView2Loader.dll"
        "$<TARGET_FILE_DIR:PoeDesktop>"
)

set(web_dist "${PROJECT_SOURCE_DIR}/web/dist")
# Refresh the local runtime assets on Web-only builds too.
add_custom_target(poe_desktop_web ALL
    COMMAND "${CMAKE_COMMAND}" -E copy_directory "${web_dist}" "$<TARGET_FILE_DIR:PoeDesktop>/web"
    DEPENDS PoeDesktop
    VERBATIM
)

install(TARGETS PoeDesktop RUNTIME DESTINATION .)
install(FILES "${POE_WEBVIEW2_SDK}/runtimes/win-x64/native/WebView2Loader.dll" DESTINATION .)
install(DIRECTORY "${web_dist}/" DESTINATION web)
install(FILES "${PROJECT_SOURCE_DIR}/README.md" DESTINATION . RENAME 使用说明.md)
install(FILES "${nlohmann_json_SOURCE_DIR}/LICENSE.MIT" DESTINATION licenses RENAME nlohmann-json.txt)
install(FILES "${POE_WEBVIEW2_SDK}/LICENSE.txt" DESTINATION licenses RENAME WebView2-license.txt)
install(FILES "${POE_WEBVIEW2_SDK}/NOTICE.txt" DESTINATION licenses RENAME WebView2-notice.txt)
