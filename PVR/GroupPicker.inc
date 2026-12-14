// SPDX-License-Identifier: GPL-3.0-or-later
// Included from the generated MediaPortal client translation unit.
bool ConfigureLocalEngine();
PVR_ERROR cPVRClientMediaPortal::CallSettingsMenuHook(const kodi::addon::PVRMenuhook& hook)
{
  const auto id = hook.GetHookId();
  if (id == 1)
    return ConfigureLocalEngine() ? PVR_ERROR_NO_ERROR : PVR_ERROR_FAILED;
  if (id != 2 && id != 3)
    return PVR_ERROR_NOT_IMPLEMENTED;

  const bool radio = id == 3;
  const string key = radio ? "radiogroup" : "tvgroup";
  vector<string> groups;
  if (!IsUp() || !SendCommand2(radio ? "ListRadioGroups\n" : "ListGroups\n", groups))
  {
    kodi::QueueNotification(QUEUE_ERROR, "Standalone TV", kodi::addon::GetLocalizedString(30995));
    return PVR_ERROR_SERVER_ERROR;
  }

  const string current = kodi::addon::GetSettingString(key);
  vector<string> labels{kodi::addon::GetLocalizedString(30994)};
  int selected = current.empty() ? 0 : -1;
  for (auto& name : groups)
  {
    uri::decode(name);
    if (name.empty() || name == "All Channels" ||
        std::find(labels.begin() + 1, labels.end(), name) != labels.end())
      continue;
    if (name == current)
      selected = static_cast<int>(labels.size());
    labels.push_back(name);
  }
  const int choice = kodi::gui::dialogs::Select::Show(
      kodi::addon::GetLocalizedString(radio ? 30993 : 30992), labels, selected);
  if (choice < 0 || static_cast<size_t>(choice) >= labels.size() || choice == selected)
    return PVR_ERROR_NO_ERROR;

  const string value = choice == 0 ? "" : labels[choice];
  kodi::addon::SetSettingString(key, value);
  if (kodi::addon::GetSettingString(key) != value)
    return PVR_ERROR_FAILED;
  TriggerChannelUpdate();
  TriggerChannelGroupsUpdate();
  return PVR_ERROR_NO_ERROR;
}
