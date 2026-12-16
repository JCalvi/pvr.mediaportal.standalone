using System;
using System.Configuration;
using System.Data.SQLite;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net.NetworkInformation;
using System.Security.Cryptography;
using System.Threading;
using System.Xml;
using TvService;
using TvLibrary.Interfaces.Integration;

[assembly: System.Reflection.AssemblyVersion("1.0.0.0")]
namespace KodiTV
{
    internal static class Host
    {
        static readonly string Database = Path.Combine(Paths.Root, "MP2TVE_3.s3db");
        static readonly string Config = Path.Combine(Paths.Root, "Gentle.config");
        static readonly string Engine = AppDomain.CurrentDomain.BaseDirectory;
        static Thread worker;
        static TvServiceThread tv;
        static bool hidden;
        static int pluginPort;
        static Process setup;
        static EventWaitHandle setupReady, setupStop;
        static Exception workerError;

        static void Report(string message)
        {
            Console.WriteLine(message);
            FileLog.Write("Host", message, null);
        }

        static void EnsureIdle()
        {
            foreach (string name in new[] { "MP2-Server", "TvService", "SetupTv", "MPStandalone.Setup" })
                foreach (var process in Process.GetProcessesByName(name))
                    using (process)
                        if (setup == null || process.Id != setup.Id)
                            throw new InvalidOperationException("Close or stop " + name + " first.");
        }

        // Only the installed, matching package supplies immutable defaults.
        // The engine can keep serving TV after Kodi or the package exits.
        static ZipArchive OpenPackage()
        {
            string dir=Path.GetFullPath(Path.Combine(Engine,".."));
            string path=File.ReadAllText(Path.Combine(dir,".package-path"));
            string expected=File.ReadAllText(Path.Combine(dir,".payload-sha256")).Trim();
            var input=File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            try
            {
                using (var hash=SHA256.Create())
                    if (!String.Equals(BitConverter.ToString(hash.ComputeHash(input)).Replace("-",""),expected,StringComparison.OrdinalIgnoreCase))
                        throw new IOException("Installed TV package changed. Start the engine through Kodi or Configure.cmd.");
                input.Position=0;
                return new ZipArchive(input,ZipArchiveMode.Read);
            }
            catch { input.Dispose(); throw; }
        }

        static ZipArchiveEntry Resource(ZipArchive package,string name)
        {
            var entry=package.GetEntry(name);
            if (entry==null) throw new IOException("Missing initialization resource: "+name);
            return entry;
        }

        static void CopyResource(ZipArchiveEntry entry,string target)
        {
            using (var source=entry.Open())
            using (var output=File.Open(target,FileMode.CreateNew,FileAccess.Write))
                source.CopyTo(output);
        }

        static void InstallMissing(ZipArchiveEntry entry,string target)
        {
            if (File.Exists(target)) return;
            // Never write through an existing junction or symbolic link.
            string dir=Path.GetDirectoryName(target);
            for (string parent=dir; parent!=null; parent=Path.GetDirectoryName(parent))
            {
                if (Directory.Exists(parent) && (File.GetAttributes(parent)&FileAttributes.ReparsePoint)!=0)
                    throw new IOException("Cannot restore resource through a linked directory: "+parent);
                if (String.Equals(parent,Paths.Root,StringComparison.OrdinalIgnoreCase)) break;
            }
            Directory.CreateDirectory(dir);
            string tmp=target+"."+Guid.NewGuid().ToString("N")+".tmp";
            try
            {
                CopyResource(entry,tmp);
                try { File.Move(tmp,target); }
                catch (IOException) { if (!File.Exists(target)) throw; }
            }
            finally { if (File.Exists(tmp)) File.Delete(tmp); }
        }

        static void LoadSettings(ZipArchive package)
        {
            string settings = Path.Combine(Paths.Root, "Settings.config");
            InstallMissing(Resource(package,"Settings.config"),settings);
            var xml = new XmlDocument { XmlResolver = null };
            xml.Load(settings);
            foreach (string key in new[] { "TimeshiftDirectory", "VerboseLogging" })
            {
                var entry = xml.SelectSingleNode("/appSettings/add[@key='" + key + "']") as XmlElement;
                if (entry != null) ConfigurationManager.AppSettings.Set(key, entry.GetAttribute("value"));
            }
        }

        static bool Verbose { get { return String.Equals(ConfigurationManager.AppSettings["VerboseLogging"],"true",StringComparison.OrdinalIgnoreCase); } }

        static void PruneGeneratedGraphs()
        {
            if (Verbose) return;
            try
            {
                if ((File.GetAttributes(Paths.Root) & FileAttributes.ReparsePoint)!=0) return;
                foreach (string path in Directory.GetFiles(Paths.Root,"*.grf",SearchOption.TopDirectoryOnly))
                {
                    string name=Path.GetFileName(path);
                    if (!System.Text.RegularExpressions.Regex.IsMatch(name,@"(?: - (?:DVBT|DVBC|DVBS|ATSC|NA Cable) Graph\.grf$|^analog\.grf$)",System.Text.RegularExpressions.RegexOptions.IgnoreCase) ||
                        (File.GetAttributes(path) & FileAttributes.ReparsePoint)!=0) continue;
                    // DirectShow graph dumps are structured storage files.
                    byte[] header=new byte[8];
                    using (var stream=File.OpenRead(path))
                        if (stream.Read(header,0,8)!=8 || BitConverter.ToString(header)!="D0-CF-11-E0-A1-B1-1A-E1") continue;
                    try { File.Delete(path); }
                    catch (IOException) {}
                    catch (UnauthorizedAccessException) {}
                }
            }
            catch (Exception ex) { FileLog.Write("Host","Graph cleanup deferred.",ex); }
        }

        static void InstallTuningData(ZipArchive package)
        {
            // Check every bundled resource, not just the existence of a folder.
            // Only absent files are restored. Existing custom tuning data stays.
            using (var input=Resource(package,"Engine/Tuning.zip").Open())
            using (var zip=new ZipArchive(input,ZipArchiveMode.Read))
            {
                foreach (var entry in zip.Entries)
                {
                    string name=entry.FullName.Replace('/','\\');
                    if (!name.StartsWith(@"TuningParameters\",StringComparison.OrdinalIgnoreCase) &&
                        !name.Equals(@"xmltv\xmltv.dtd",StringComparison.OrdinalIgnoreCase))
                        throw new IOException("Unexpected tuning resource.");
                    if (name.Contains(":") || name.Split('\\').Contains("..") || name.EndsWith("\\"))
                        throw new IOException("Invalid tuning resource path.");
                    string target=Path.GetFullPath(Path.Combine(Paths.Root,name));
                    if (!target.StartsWith(Paths.Root+"\\",StringComparison.OrdinalIgnoreCase))
                        throw new IOException("Invalid tuning file path.");
                    InstallMissing(entry,target);
                }
            }
            // Obsolete extraction marker; remove only the exact generated file.
            string marker=Path.Combine(Paths.Root,".tuning-v1");
            if (File.Exists(marker) && (File.GetAttributes(marker)&FileAttributes.ReparsePoint)==0 &&
                File.ReadAllText(marker)=="1") File.Delete(marker);
        }

        static void Prepare(ZipArchive package)
        {
            InstallTuningData(package);
            bool first = !File.Exists(Database);
            string pending = Database + ".initializing";
            bool imported = File.Exists(pending);
            if (first)
            {
                string source = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),
                    @"Team MediaPortal\MP2-Server\Database\MP2TVE_3.s3db");
                imported = File.Exists(source);
                string temporary = Database + "." + Guid.NewGuid().ToString("N") + ".tmp";
                try
                {
                    if (!imported) CopyResource(Resource(package,"Engine/Empty.tve3"),temporary);
                    else using (var input = File.Open(source, FileMode.Open, FileAccess.Read, FileShare.None))
                    {
                        foreach (string suffix in new[] { "-wal", "-journal" })
                            if (File.Exists(source + suffix) && new FileInfo(source + suffix).Length > 0)
                                throw new IOException("Pending SQLite journal. Close MP2 cleanly before copying.");
                        using (var output = File.Open(temporary, FileMode.CreateNew, FileAccess.Write))
                            input.CopyTo(output);
                    }
                    File.WriteAllText(pending, "Initialize private TV database");
                    File.Move(temporary, Database);
                }
                finally { if (File.Exists(temporary)) File.Delete(temporary); }
                Report(imported ? "Copied the stopped MP2 database." : "Created a new standalone TV database.");
            }
            string folder = ConfigurationManager.AppSettings["TimeshiftDirectory"];
            if (String.IsNullOrWhiteSpace(folder)) folder = Path.Combine(Paths.Root, "Timeshift");
            folder = Environment.ExpandEnvironmentVariables(folder);
            if (folder.Length < 4 || folder.Substring(1,2) != @":\" || folder.Contains(";") ||
                Path.GetFullPath(folder).TrimEnd('\\').Length <= 2)
                throw new IOException("Choose a dedicated local timeshift folder.");
            string timeshift = Directory.CreateDirectory(folder).FullName;
            string marker = Path.Combine(timeshift, ".koditv");
            if (!File.Exists(marker))
            {
                if (Directory.GetFileSystemEntries(timeshift).Length != 0)
                    throw new IOException("Use a new, empty timeshift directory.");
                File.WriteAllText(marker,"KodiTV timeshift buffer");
            }
            Report("Timeshift directory: " + timeshift);
            string recordings = Directory.CreateDirectory(Path.Combine(Paths.Root, "Recordings")).FullName;
            if (Paths.Root.Contains(";")) throw new IOException("The profile path contains a semicolon.");
            string connection = "Data Source=" + Database + ";Pooling=true;FailIfMissing=true;Version=3;journal_mode=WAL;";
            using (var db = new SQLiteConnection(connection))
            {
                db.Open();
                using (var command = db.CreateCommand())
                {
                    command.CommandText = "PRAGMA integrity_check";
                    if (Convert.ToString(command.ExecuteScalar()) != "ok") throw new InvalidDataException("Database integrity check failed.");
                    command.CommandText = "SELECT versionNumber FROM version";
                    if (Convert.ToInt32(command.ExecuteScalar()) != 61) throw new InvalidDataException("Expected TVE3 schema 61.");
                    command.CommandText = "SELECT count(*) FROM channel WHERE isTv=1 AND visibleInGuide=1";
                    int visible = Convert.ToInt32(command.ExecuteScalar());
                    if (visible == 0) Report("No visible TV channels yet. Scan in Standalone TV Configuration.");
                    Report("Schema 61 verified. Visible TV channels: " + visible);
                    string revision=File.ReadAllText(Path.Combine(Engine,"..",".payload-sha256")).Trim();
                    string profileRevision=Path.Combine(Paths.Root,".profile-package");
                    bool changed=!File.Exists(profileRevision) || File.ReadAllText(profileRevision).Trim()!=revision;
                    if (!first && changed) Backup.ForUpdate(db);
                    if (setup != null) Backup.ForSetup(db);
                    using (var tx = db.BeginTransaction())
                    {
                        command.Transaction = tx;
                        // Add the upstream 1.39 DVB-C setting without changing the base MP2 schema version.
                        command.CommandText = "SELECT count(*) FROM pragma_table_info('card') WHERE lower(name)='symbolratemultiplier'";
                        if (Convert.ToInt32(command.ExecuteScalar()) == 0)
                        {
                            command.CommandText = "ALTER TABLE card ADD COLUMN symbolRateMultiplier INTEGER NOT NULL DEFAULT 0";
                            command.ExecuteNonQuery();
                            Report("Added DVB-C symbol rate multiplier to SQLite database.");
                        }
                        // TVE3 derives tuner and EPG controller targets from the server row.
                        if (imported)
                        {
                            // Do not execute a deletion queue copied from another installation.
                            command.CommandText = "DELETE FROM pendingdeletion";
                            command.ExecuteNonQuery();
                        }
                        command.CommandText = "INSERT INTO server(isMaster,hostName,rtspPort) SELECT 1,'127.0.0.1',554 WHERE NOT EXISTS (SELECT 1 FROM server)";
                        command.ExecuteNonQuery();
                        command.CommandText = "SELECT count(*) FROM server";
                        if (Convert.ToInt32(command.ExecuteScalar()) != 1)
                            throw new InvalidDataException("Expected one local TV server.");
                        command.CommandText = "UPDATE server SET hostName='127.0.0.1' WHERE isMaster=1";
                        if (command.ExecuteNonQuery() != 1) throw new InvalidDataException("Missing master TV server.");
                        command.CommandText = "UPDATE card SET recordingFolder=CASE WHEN @initial=1 OR COALESCE(recordingFolder,'')='' THEN @rec ELSE recordingFolder END,timeshiftingFolder=@ts";
                        command.Parameters.AddWithValue("@initial", first || imported ? 1 : 0);
                        command.Parameters.AddWithValue("@rec", recordings);
                        command.Parameters.AddWithValue("@ts", timeshift);
                        command.ExecuteNonQuery();
                        command.CommandText = "INSERT INTO setting(tag,value) SELECT 'pluginTVServerKodi','true' WHERE NOT EXISTS (SELECT 1 FROM setting WHERE tag='pluginTVServerKodi')";
                        command.ExecuteNonQuery();
                        command.CommandText = "UPDATE setting SET value='true' WHERE tag='pluginTVServerKodi'";
                        if (command.ExecuteNonQuery() != 1) throw new InvalidDataException("Expected one TVServerKodi setting.");
                        command.CommandText = "INSERT INTO setting(tag,value) SELECT 'TVServerKodi.port','9596' WHERE NOT EXISTS (SELECT 1 FROM setting WHERE tag='TVServerKodi.port')";
                        command.ExecuteNonQuery();
                        command.CommandText = "SELECT value FROM setting WHERE tag='TVServerKodi.port'";
                        if (!Int32.TryParse(Convert.ToString(command.ExecuteScalar()), out pluginPort) || pluginPort < 1 || pluginPort > 65535)
                            throw new InvalidDataException("Invalid TVServerKodi port.");
                        tx.Commit();
                        if (File.Exists(pending)) File.Delete(pending);
                        Report("Local database master: 127.0.0.1");
                        if (changed) File.WriteAllText(profileRevision,revision);
                    }
                }
            }
            var xml = new XmlDocument { XmlResolver = null };
            xml.Load(Path.Combine(Engine, "Gentle.template"));
            var provider = (XmlElement)xml.SelectSingleNode("/Gentle.Framework/DefaultProvider");
            provider.SetAttribute("name", "SQLite");
            provider.SetAttribute("connectionString", connection);
            xml.Save(Config);
            AppDomain.CurrentDomain.SetData("KodiTV.DataPath", Paths.Root);
            AppDomain.CurrentDomain.SetData("KodiTV.Buffer", timeshift);
            AppDomain.CurrentDomain.SetData("KodiTV.Recordings", recordings);
            ConfigurationManager.AppSettings.Set("GentleConfigFile", Config);
            Report("Local database: " + Database);
        }

        static void Start(bool checkOnly)
        {
            TvControl.RemoteControl.HostName = "127.0.0.1";
            IntegrationProviderHelper.Register(".", null);
            tv = new TvServiceThread();
            Gentle.Common.Configurator.AddFileHandler(Config);
            var provider = Gentle.Framework.ProviderFactory.GetDefaultProvider();
            var builder = new SQLiteConnectionStringBuilder(provider.ConnectionString);
            if (!String.Equals(provider.Name, "SQLite", StringComparison.OrdinalIgnoreCase) ||
                !String.Equals(Path.GetFullPath(builder.DataSource), Database, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Unexpected database target. Stopping.");
            Report("TVE3 database check passed. Channels: " + TvDatabase.Channel.ListAll().Count);
            if (checkOnly)
            {
                var writer = Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("FC50BED6-FE38-42D3-B831-771690091A6E"), true));
                try
                {
                    using (var process = Process.GetCurrentProcess())
                        foreach (ProcessModule module in process.Modules)
                            if (String.Equals(module.FileName, Path.Combine(Engine,"TsWriter.ax"), StringComparison.OrdinalIgnoreCase))
                            {
                                Report("Local TsWriter loaded: " + module.FileName);
                                return;
                            }
                    throw new IOException("The bundled TsWriter filter was not loaded. Check the KodiTV runtime files.");
                }
                finally { System.Runtime.InteropServices.Marshal.FinalReleaseComObject(writer); }
            }
            EnsureIdle();
            TvControl.RemoteControl.HostName = "127.0.0.1";
            foreach (var ep in IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners())
                if (ep.Port == pluginPort) throw new IOException("TVServerKodi port " + pluginPort + " already in use.");
            worker = new Thread(delegate()
            {
                try { tv.OnStart(); }
                catch (Exception ex) { workerError = ex; }
            });
            worker.IsBackground = true;
            worker.Start();
            bool initialized = false;
            for (int i = 0; i < 90; i++)
            {
                if (!worker.IsAlive) throw new InvalidOperationException("TV engine exited during startup.", workerError);
                if (Lifetime.Stop.WaitOne(0)) throw new OperationCanceledException();
                if (tv.InitializedEvent.WaitOne(1000)) { initialized = true; break; }
            }
            if (!initialized) throw new TimeoutException("TV engine startup exceeded 90 seconds.");
            // Avoid creating a second PVR user. Disconnecting a PVR client
            // runs StopTimeshift under the shared plugin command mutex.
            TvControl.RemoteControl.HostName = "127.0.0.1";
            Report("MediaPortal PVR Standalone 1.0.10 .NET Framework 4.8 x64. TV control host: " + TvControl.RemoteControl.HostName);
            bool listening = false;
            for (int i = 0; i < 50 && worker.IsAlive; i++)
            {
                foreach (var endpoint in IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners())
                    if (endpoint.Port == pluginPort)
                    {
                        if (!endpoint.Address.Equals(System.Net.IPAddress.Loopback))
                            throw new IOException("Unexpected TVServerKodi listener: " + endpoint);
                        listening = true;
                    }
                if (listening) break;
                Thread.Sleep(200);
            }
            if (!listening) throw new IOException("No listener on port " + pluginPort + ". Check PluginManager entries in MPStandalone.log.");
            PruneGeneratedGraphs();
            Report("TVServerKodi listening on 127.0.0.1:" + pluginPort);
            Report(hidden ? "READY" : "READY. Close Kodi then press Enter to stop.");
            if (setup == null)
            {
                using (var state = System.IO.MemoryMappedFiles.MemoryMappedFile.CreateNew(@"Local\MPStandalone.v1.Engine", 8))
                using (var view = state.CreateViewAccessor())
                {
                    view.Write(0, Process.GetCurrentProcess().Id);
                    view.Write(4, pluginPort);
                    Lifetime.Wait(worker, hidden, tv.RecordingActive);
                }
            }
            else
            {
                setupReady.Set();
                while (worker.IsAlive && !setup.HasExited && !setupStop.WaitOne(250) && !Lifetime.Stop.WaitOne(0)) { }
                Lifetime.FinishRecordings(worker, tv.RecordingActive);
            }
            if (!worker.IsAlive) throw new InvalidOperationException("Engine stopped unexpectedly.", workerError);
        }

        static int Main(string[] args)
        {
            Directory.SetCurrentDirectory(Engine);
            string action = args.Length == 0 ? "--console" : args[0];
            if (action == "--addon-start")
            {
                try
                {
                    int status = Lifetime.Control("--start");
                    if (status != 0) return status;
                    using (var state = System.IO.MemoryMappedFiles.MemoryMappedFile.OpenExisting(@"Local\MPStandalone.v1.Engine"))
                    using (var view = state.CreateViewAccessor())
                    {
                        int port = view.ReadInt32(4);
                        if (port < 1 || port > 65535) return 1;
                        using (var current = Process.GetProcessById(view.ReadInt32(0)))
                        {
                            if (!String.Equals(current.MainModule.FileName,Path.Combine(Engine,"MPStandalone.exe"),StringComparison.OrdinalIgnoreCase))
                            {
                                Report("Reusing an earlier engine until Kodi exits: " + current.MainModule.FileName);
                                return 131072 + port;
                            }
                        }
                        return 65536 + port;
                    }
                }
                catch (Exception ex) { Report("Cannot attach to KodiTV. Stop older instances first. " + ex); return 1; }
            }
            if (action == "--start" || action == "--stop" || action == "--keep" || action == "--release") return Lifetime.Control(action);
            if (action == "--configure")
            {
                int pid;
                if (args.Length != 2 || !Int32.TryParse(args[1],out pid)) return 5;
                try
                {
                    setup = Process.GetProcessById(pid);
                    if (!String.Equals(setup.MainModule.FileName,Path.Combine(Engine,"MPStandalone.Setup.exe"),StringComparison.OrdinalIgnoreCase)) return 5;
                    string prefix = @"Local\MPStandalone.Setup." + pid;
                    setupReady = EventWaitHandle.OpenExisting(prefix+".Ready");
                    setupStop = EventWaitHandle.OpenExisting(prefix+".Stop");
                }
                catch (Exception ex) { Report("Setup startup failed: " + ex); return 5; }
            }
            hidden = action == "--background" || setup != null;
            if (!hidden && action != "--console" && action != "--check") return 5;
            using (var single = new Mutex(false, @"Local\JCalviKodiTVTrial"))
            {
                try { if (!single.WaitOne(0)) return 2; }
                catch (AbandonedMutexException) { }
                if (!hidden) Lifetime.Stop.Reset();
                int exitCode = 1;
                try
                {
                    EnsureIdle();
                    Directory.CreateDirectory(Paths.Root);
                    Report("MediaPortal TV Server Standalone " + FileVersionInfo.GetVersionInfo(typeof(Paths).Assembly.Location).ProductVersion + " | x64 | " + System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription);
                    using (var package=OpenPackage())
                    {
                        LoadSettings(package);
                        AppDomain.CurrentDomain.SetData("KodiTV.VerboseLogging",Verbose);
                        Prepare(package);
                    }
                    Start(args.Length == 1 && args[0] == "--check");
                    exitCode = 0;
                    return 0;
                }
                catch (Exception ex)
                {
                    Report("FAILED: " + ex);
                    return 1;
                }
                finally
                {
                    Lifetime.Ready.Reset();
                    if (worker != null && worker.IsAlive)
                    {
                        tv.RequestStop();
                        if (!worker.Join(25000)) { Report("Shutdown timeout. Check the log."); Environment.Exit(3); }
                        else Report("TV thread exited.");
                    }
                    // A plugin may leave a foreground socket thread alive after TVE3
                    // shuts down. Keep the instance mutex until the process exits.
                    if (worker != null) Environment.Exit(exitCode);
                    single.ReleaseMutex();
                }
            }
        }
    }
}
