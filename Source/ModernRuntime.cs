// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.Collections.Specialized;
using System.Configuration;
using System.Reflection;
namespace MPStandalone.Runtime
{
    public static class Settings
    {
        public static string ConfigurationFile =>
            Assembly.GetEntryAssembly().Location + ".config";
        public static NameValueCollection AppSettings { get; } =
            new NameValueCollection(ConfigurationManager.AppSettings);
    }
}
