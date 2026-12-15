using System;
using System.IO;
using System.Text;
using Mediaportal.TV.Server.TVLibrary.IntegrationProvider.Interfaces;

namespace KodiTV
{
    public sealed class Provider : IIntegrationProvider
    {
        private readonly Paths paths = new Paths();
        private readonly FileLog logger = new FileLog();
        public IPathManager PathManager { get { return paths; } }
        public ILogger Logger { get { return logger; } }
    }

    public sealed class Paths : IPathManager
    {
        public static readonly string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MPStandalone");
        public string GetPath(string pattern)
        {
            string value = (pattern ?? "").Replace("<TVCORE>", Root).Replace("<DATA>", Root)
                .Replace("<LOG>", Path.Combine(Root, "Log")).Replace("<DATABASE>", Root)
                .Replace("<CONFIG>", Root).Replace("<PLUGINS>", Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "Plugins"))
                .Replace("<APPLICATION_ROOT>", AppDomain.CurrentDomain.BaseDirectory);
            return Path.GetFullPath(Path.Combine(Root, value));
        }
        public bool Exists(string label) { return Directory.Exists(GetPath("<" + label.Trim('<','>') + ">")); }
        public void SetPath(string label, string pattern) { throw new NotSupportedException("Fixed KodiTV paths: " + label); }
        public void RemovePath(string label) { throw new NotSupportedException("Fixed KodiTV paths: " + label); }
        public bool LoadPaths(string filename) { return false; }
    }

    public sealed class FileLog : ILogger
    {
        private static bool Verbose { get { return String.Equals(System.Configuration.ConfigurationManager.AppSettings["VerboseLogging"],"true",StringComparison.OrdinalIgnoreCase); } }
        static readonly object Gate = new object();
        public static void Write(string level, string message, Exception error, params object[] args)
        {
            if (!Verbose && (level == "Debug" || level == "Info") && error == null &&
                (message == null || !(message.StartsWith("PluginManager:") ||
                  message.StartsWith("TVServerKodi: Start timeshift") ||
                  message.StartsWith("Controller: StartTimeShifting") ||
                  message.StartsWith("Controller:Timeshifting stopped") ||
                  message.StartsWith("RTSP:") || message.StartsWith("user:") && message.Contains("add stream:") ||
                  message.StartsWith("TV Service:") || message.StartsWith("TVServerKodi: Start listening") ||
                  message.StartsWith("Exception while loading ITvServerPlugin")))) return;
            if (args != null && args.Length != 0)
            {
                try { message = String.Format(message, args); } catch (FormatException) { }
            }
            string line = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff") + " " + level + " " + message;
            if (error != null) line += " " + error;
            lock (Gate)
            {
                try
                {
                    string folder = Directory.CreateDirectory(Path.Combine(Paths.Root, "Log")).FullName;
                    string path = Path.Combine(folder, String.Equals(AppDomain.CurrentDomain.FriendlyName, "MPStandalone.Setup.exe", StringComparison.OrdinalIgnoreCase) ? "MPStandalone.Setup.log" : "MPStandalone.log");
                    if (File.Exists(path) && new FileInfo(path).Length >= 2*1024*1024)
                    {
                        File.Delete(path+".3");
                        for (int i=2;i>=1;i--)
                            if (File.Exists(path+"."+i)) File.Move(path+"."+i,path+"."+(i+1));
                        File.Move(path,path+".1");
                    }
                    File.AppendAllText(path, line + Environment.NewLine, Encoding.UTF8);
                }
                catch (IOException) { Console.Error.WriteLine(line); }
                catch (UnauthorizedAccessException) { Console.Error.WriteLine(line); }
            }
        }
        public void Debug(Type caller, string message, params object[] args) { Write("Debug", message, null, args); }
        public void Debug(Type caller, string message, Exception error, params object[] args) { Write("Debug", message, error, args); }
        public void Debug(string message, params object[] args) { Write("Debug", message, null, args); }
        public void Debug(string message, Exception error, params object[] args) { Write("Debug", message, error, args); }
        public void Info(Type caller, string message, params object[] args) { Write("Info", message, null, args); }
        public void Info(Type caller, string message, Exception error, params object[] args) { Write("Info", message, error, args); }
        public void Info(string message, params object[] args) { Write("Info", message, null, args); }
        public void Info(string message, Exception error, params object[] args) { Write("Info", message, error, args); }
        public void Warn(Type caller, string message, params object[] args) { Write("Warn", message, null, args); }
        public void Warn(Type caller, string message, Exception error, params object[] args) { Write("Warn", message, error, args); }
        public void Warn(string message, params object[] args) { Write("Warn", message, null, args); }
        public void Warn(string message, Exception error, params object[] args) { Write("Warn", message, error, args); }
        public void Error(Type caller, string message, params object[] args) { Write("Error", message, null, args); }
        public void Error(Type caller, string message, Exception error, params object[] args) { Write("Error", message, error, args); }
        public void Error(Type caller, Exception error) { Write("Error", "", error); }
        public void Error(string message, params object[] args) { Write("Error", message, null, args); }
        public void Error(string message, Exception error, params object[] args) { Write("Error", message, error, args); }
        public void Error(Exception error) { Write("Error", "", error); }
        public void Critical(Type caller, string message, params object[] args) { Write("Critical", message, null, args); }
        public void Critical(Type caller, string message, Exception error, params object[] args) { Write("Critical", message, error, args); }
        public void Critical(Type caller, Exception error) { Write("Critical", "", error); }
        public void Critical(string message, params object[] args) { Write("Critical", message, null, args); }
        public void Critical(string message, Exception error, params object[] args) { Write("Critical", message, error, args); }
        public void Critical(Exception error) { Write("Critical", "", error); }
    }
}
