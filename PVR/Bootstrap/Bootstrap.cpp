// SPDX-License-Identifier: GPL-3.0-or-later
#include <windows.h>
#include <shellapi.h>
#include <string>
int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int)
{
    int count = 0;
    LPWSTR* argv = CommandLineToArgvW(GetCommandLineW(), &count);
    if (!argv) return 1;
    std::wstring action = count == 2 ? argv[1] : L"";
    LocalFree(argv);
    if (action != L"--start" && action != L"--setup" && action != L"--stage") return 5;
    wchar_t module[32768], system[MAX_PATH];
    DWORD n = GetModuleFileNameW(nullptr, module, 32768);
    UINT m = GetSystemDirectoryW(system, MAX_PATH);
    if (!n || n >= 32768 || !m || m >= MAX_PATH) return 1;
    std::wstring dir(module, n);
    dir.resize(dir.find_last_of(L'\\'));
    std::wstring ps = std::wstring(system) + L"\\WindowsPowerShell\\v1.0\\powershell.exe";
    std::wstring cmd = L"\"" + ps + L"\" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"" +
        dir + L"\\RuntimeBootstrap.ps1\" -Action " + action.substr(2);
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi{};
    if (!CreateProcessW(ps.c_str(), cmd.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
                        nullptr, dir.c_str(), &si, &pi))
    {
        if (action == L"--setup") MessageBoxW(nullptr, L"Cannot start runtime bootstrap.", L"Standalone TV", MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread);
    DWORD code = 1;
    if (WaitForSingleObject(pi.hProcess, INFINITE) == WAIT_OBJECT_0)
        GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    if (code == 1 && action == L"--setup")
        MessageBoxW(nullptr, L"TV configuration could not start. See %LOCALAPPDATA%\\MPStandalone\\Log\\RuntimeBootstrap.log and MPStandalone.Bundle.log.", L"Standalone TV", MB_ICONERROR);
    return static_cast<int>(code);
}
