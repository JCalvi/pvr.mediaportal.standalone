using System;
using System.Configuration;
using System.Data.SQLite;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Windows.Forms;
using KodiTV;
using TvControl;
using TvLibrary.Interfaces.Integration;

namespace SetupTv
{
    // Configuration can attach to the matching engine or start a temporary one. Never control a Windows service.
    internal static class ServiceHelper
    {
        internal static Process Engine;
        public static bool IsRunning { get { return Engine != null && !Engine.HasExited; } }
        public static bool IsStopped { get { return !IsRunning; } }
        public static bool IsInitialized { get { return IsRunning; } }
    }

    internal static class SetupEntry
    {
        static void OpenSettings()
        {
            string config = Path.Combine(Paths.Root, "Gentle.config");
            IntegrationProviderHelper.Register(".", null);
            ConfigurationManager.AppSettings.Set("GentleConfigFile", config);
            Gentle.Common.Configurator.AddFileHandler(config);
            var provider = Gentle.Framework.ProviderFactory.GetDefaultProvider();
            var builder = new SQLiteConnectionStringBuilder(provider.ConnectionString);
            if (!String.Equals(provider.Name,"SQLite",StringComparison.OrdinalIgnoreCase) ||
                !String.Equals(Path.GetFullPath(builder.DataSource),Path.Combine(Paths.Root,"MP2TVE_3.s3db"),StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Unexpected setup database.");
            RemoteControl.HostName = "127.0.0.1";
            FileLog.Write("Setup", "Opening Standalone TV Configuration for " + builder.DataSource, null);

            using (var form = new SetupTvSettingsForm())
            using (var timer = new System.Windows.Forms.Timer())
            {
                timer.Interval = 1000;
                timer.Tick += delegate {
                    if (ServiceHelper.IsRunning) return;
                    timer.Stop();
                    MessageBox.Show("KodiTV stopped. Close configuration and check the log.");
                    form.Close();
                };
                timer.Start();
                Application.Run(form);
            }
        }

        [STAThread]
        static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            string engine = AppDomain.CurrentDomain.BaseDirectory;
            Directory.SetCurrentDirectory(engine);
            FileLog.Write("Setup", "MediaPortal TV Server Standalone " + FileVersionInfo.GetVersionInfo(typeof(SetupEntry).Assembly.Location).ProductVersion + " | x64 | " + System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription, null);
            using (var guard = new Mutex(false, @"Local\KodiTV.v1.Configuration"))
            {
                try { if (!guard.WaitOne(0)) { MessageBox.Show("Standalone TV Configuration is already open."); return; } }
                catch (AbandonedMutexException) { }
                int pid = Process.GetCurrentProcess().Id;
                string prefix = @"Local\MPStandalone.Setup." + pid;
                using (var ready = new EventWaitHandle(false, EventResetMode.ManualReset, prefix+".Ready"))
                using (var stop = new EventWaitHandle(false, EventResetMode.ManualReset, prefix+".Stop"))
                {
                    try
                    {
                        if (args.Length==1 && args[0]=="--from-addon" && (Process.GetProcessesByName("MPStandalone").Length!=0 || Process.GetProcessesByName("KodiTV").Length!=0))
                        {
                            using (var state=System.IO.MemoryMappedFiles.MemoryMappedFile.OpenExisting(@"Local\MPStandalone.v1.Engine"))
                            using (var view=state.CreateViewAccessor())
                            using (var active=Process.GetProcessById(view.ReadInt32(0)))
                            {
                                if (!String.Equals(active.MainModule.FileName,Path.Combine(engine,"MPStandalone.exe"),StringComparison.OrdinalIgnoreCase))
                                    {
                                    FileLog.Write("Setup", "Engine mismatch: active=" + active.MainModule.FileName + " setup=" + engine, null);
                                    throw new IOException("The running engine differs from this configuration tool. Reopen Configure standalone TV from Kodi's client-specific settings.");
                                }
                                var opts=new SQLiteConnectionStringBuilder { DataSource=Path.Combine(Paths.Root,"MP2TVE_3.s3db"), FailIfMissing=true, Pooling=false };
                                using (var db=new SQLiteConnection(opts.ConnectionString + ";journal_mode=WAL;"))
                                {
                                    db.Open();
                                    Backup.ForSetup(db);
                                }
                                ServiceHelper.Engine=active;
                                try { OpenSettings(); }
                                finally { ServiceHelper.Engine=null; }
                                return;
                            }
                        }
                        foreach (string name in new [] {"Kodi", "MPStandalone", "KodiTV", "MP2-Server", "TvService"})
                            if (Process.GetProcessesByName(name).Length != 0)
                                throw new InvalidOperationException("Close " + name + " before opening Standalone TV Configuration.");
                        ServiceHelper.Engine = Process.Start(new ProcessStartInfo(Path.Combine(engine,"MPStandalone.exe"),"--configure "+pid)
                            { UseShellExecute=false, CreateNoWindow=true, WorkingDirectory=engine });
                        var elapsed = Stopwatch.StartNew();
                        while (!ready.WaitOne(200))
                            if (ServiceHelper.IsStopped || elapsed.Elapsed.TotalSeconds > 110)
                                throw new IOException("The temporary engine failed to start. Check MPStandalone.log.");
                        OpenSettings();
                    }
                    catch (Exception ex)
                    {
                        FileLog.Write("Setup", "Configuration failed", ex);
                        MessageBox.Show(ex.Message + Environment.NewLine + Path.Combine(Paths.Root,@"Log\MPStandalone.Setup.log"),"Standalone TV Configuration");
                    }
                    finally
                    {
                        stop.Set();
                        if (ServiceHelper.Engine != null)
                        {
                            if (!ServiceHelper.Engine.WaitForExit(5000)) MessageBox.Show("KodiTV is still running. It will finish active recordings before closing. See MPStandalone.log.");
                            ServiceHelper.Engine.Dispose();
                        }
                        guard.ReleaseMutex();
                    }
                }
            }
        }
    }
}
