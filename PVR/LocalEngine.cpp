// SPDX-License-Identifier: GPL-3.0-or-later
#include <kodi/AddonBase.h>
#include <kodi/Filesystem.h>
#include <kodi/General.h>
#include <windows.h>
#include <filesystem>
#include <stdexcept>
#include <system_error>

namespace {
int Launch(bool setup)
{
  try
  {
    auto dir = std::filesystem::u8path(kodi::vfs::TranslateSpecialProtocol(kodi::addon::GetAddonPath()));
    auto file = dir / L"MPStandalone.Bundle.exe";
    if (!file.is_absolute()) throw std::runtime_error("Invalid standalone add-on directory");
    std::wstring cmd = L"\"" + file.wstring() + (setup ? L"\" --setup" : L"\" --start");
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi{};
    if (!CreateProcessW(file.c_str(), cmd.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
                        nullptr, dir.c_str(), &si, &pi))
      throw std::system_error(GetLastError(), std::system_category());
    CloseHandle(pi.hThread);
    DWORD status=0;
    if (!setup && (WaitForSingleObject(pi.hProcess,150000)!=WAIT_OBJECT_0 ||
                   !GetExitCodeProcess(pi.hProcess,&status))) status=4;
    CloseHandle(pi.hProcess);
    return static_cast<int>(status);
  }
  catch (const std::exception& ex)
  {
    kodi::Log(ADDON_LOG_ERROR,"MPStandalone launch failed: %s",ex.what());
    return 1;
  }
}
}

int StartLocalEngine()
{
  const int code=Launch(false);
  if (code>131072 && code<=196607)
  {
    kodi::QueueNotification(QUEUE_INFO,"Standalone TV","Previous engine still active. After recordings finish, exit Kodi and wait for MPStandalone.exe to close before restarting.");
    return code-131072;
  }
  if (code>65536 && code<=131071) return code-65536;
  kodi::Log(ADDON_LOG_ERROR,"MPStandalone start failed (%d). Check %%LOCALAPPDATA%%\\MPStandalone\\Log.",code);
  kodi::QueueNotification(QUEUE_ERROR,"Standalone TV","TV engine unavailable. Close other TV servers and check MPStandalone.log.");
  return 0;
}

bool ConfigureLocalEngine() { return Launch(true)==0; }
