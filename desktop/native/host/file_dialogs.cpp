#include "host.hpp"

#include <shobjidl.h>
#include <memory>

namespace poe {
namespace {

struct Release {
    void operator()(IUnknown* value) const { if (value) value->Release(); }
};
using DialogPtr = std::unique_ptr<IFileDialog, Release>;

DialogPtr make_file_dialog(bool save) {
    if (save) {
        IFileSaveDialog* dialog = nullptr;
        if (FAILED(CoCreateInstance(CLSID_FileSaveDialog, nullptr, CLSCTX_INPROC_SERVER, IID_IFileSaveDialog,
                                    reinterpret_cast<void**>(&dialog)))) throw std::runtime_error("无法打开保存对话框");
        return DialogPtr(dialog);
    }
    IFileOpenDialog* dialog = nullptr;
    if (FAILED(CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_INPROC_SERVER, IID_IFileOpenDialog,
                                reinterpret_cast<void**>(&dialog)))) throw std::runtime_error("无法打开文件对话框");
    return DialogPtr(dialog);
}

std::optional<std::filesystem::path> show_file_dialog(HWND owner, bool save, const wchar_t* folder_title = nullptr,
                                                      bool log = false) {
    auto dialog = make_file_dialog(save);
    DWORD flags = FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST;
    if (folder_title) flags |= FOS_PICKFOLDERS;
    else flags |= save ? FOS_OVERWRITEPROMPT : FOS_FILEMUSTEXIST;
    dialog->SetOptions(flags);
    if (!folder_title) {
        const COMDLG_FILTERSPEC filter{log ? L"日志文件" : L"JSON 配置文件", log ? L"*.txt" : L"*.json"};
        dialog->SetFileTypes(1, &filter);
        if (save) dialog->SetDefaultExtension(log ? L"txt" : L"json");
    } else {
        dialog->SetTitle(folder_title);
    }
    const auto result = dialog->Show(owner);
    if (result == HRESULT_FROM_WIN32(ERROR_CANCELLED)) return std::nullopt;
    if (FAILED(result)) throw std::runtime_error("文件对话框失败");
    IShellItem* raw_item = nullptr;
    if (FAILED(dialog->GetResult(&raw_item))) throw std::runtime_error("无法读取选择结果");
    const std::unique_ptr<IShellItem, Release> item(raw_item);
    wchar_t* path = nullptr;
    if (FAILED(item->GetDisplayName(SIGDN_FILESYSPATH, &path))) throw std::runtime_error("无法读取文件路径");
    const std::unique_ptr<wchar_t, decltype(&CoTaskMemFree)> owned(path, &CoTaskMemFree);
    return std::filesystem::path(owned.get());
}

}

std::optional<std::filesystem::path> pick_folder(HWND owner, const wchar_t* title) {
    return show_file_dialog(owner, false, title);
}
std::optional<std::filesystem::path> pick_task_file(HWND owner, bool save) { return show_file_dialog(owner, save); }
std::optional<std::filesystem::path> pick_log_file(HWND owner) { return show_file_dialog(owner, true, nullptr, true); }

}
