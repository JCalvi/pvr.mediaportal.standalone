// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Diagnostics;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Threading;
using System.Windows.Forms;
using System.Text.RegularExpressions;
using System.Linq;

static class Bundle
{
    static readonly string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MPStandalone");
    static readonly string Runtime = Path.Combine(Root,"Runtime");
    static readonly string History = Path.Combine(Runtime,".last-good");
    static bool Same(string a,string b) { return String.Equals(a,b,StringComparison.OrdinalIgnoreCase); }
    static bool VersionName(string id) { return Regex.IsMatch(id ?? "", @"^\d{1,6}\.\d{1,6}\.\d{1,6}$"); }
    static bool RuntimeName(string id)
    {
        return VersionName(id) || Regex.IsMatch(id ?? "", @"^(?:\d{1,6}\.\d{1,6}\.\d{1,6}-)?[0-9A-Fa-f]{64}$");
    }
    static bool IsLink(string path) { return (File.GetAttributes(path) & FileAttributes.ReparsePoint)!=0; }
    // Recognize an older active engine solely to let it finish recordings.
    static string HostFile(string engine)
    {
        string current=Path.Combine(engine,"MPStandalone.exe");
        return File.Exists(current) ? current : Path.Combine(engine,"KodiTV.exe");
    }
    static string SetupFile(string engine)
    {
        string current=Path.Combine(engine,"MPStandalone.Setup.exe");
        return File.Exists(current) ? current : Path.Combine(engine,"SetupTv.exe");
    }
    static Process[] EngineProcesses()
    {
        return new[]{"MPStandalone","MPStandalone.Setup","KodiTV","SetupTv"}
            .SelectMany(name=>Process.GetProcessesByName(name)).ToArray();
    }
    static bool Complete(string dir)
    {
        return Directory.Exists(dir) && !IsLink(dir) &&
            Directory.Exists(Path.Combine(dir,"Engine")) && !IsLink(Path.Combine(dir,"Engine")) &&
            File.Exists(HostFile(Path.Combine(dir,"Engine"))) &&
            File.Exists(SetupFile(Path.Combine(dir,"Engine"))) &&
            ((File.Exists(Path.Combine(dir,".package-path")) && File.Exists(Path.Combine(dir,".payload-sha256"))) ||
             (File.Exists(Path.Combine(dir,"Settings.config")) && File.Exists(Path.Combine(dir,"Engine","Empty.tve3"))));
    }
    static bool SafeTree(string dir)
    {
        if (IsLink(dir)) return false;
        foreach (string path in Directory.GetFileSystemEntries(dir))
        {
            if (IsLink(path)) return false;
            if (Directory.Exists(path) && !SafeTree(path)) return false;
        }
        return true;
    }
    static bool Matches(string dir,string hash)
    {
        string marker=Path.Combine(dir,".payload-sha256");
        return Complete(dir) && File.Exists(marker) && !IsLink(marker) && Same(File.ReadAllText(marker).Trim(),hash);
    }
    static bool InitializationEntry(string name)
    {
        return name=="Settings.config" || name=="Engine/Empty.tve3" || name=="Engine/Tuning.zip";
    }
    static void WritePackagePath(string dir,string path)
    {
        string marker=Path.Combine(dir,".package-path");
        if (File.Exists(marker))
        {
            if (IsLink(marker)) throw new IOException("Invalid package path marker.");
            if (Same(File.ReadAllText(marker),path)) return;
        }
        string tmp=Path.Combine(dir,".package-"+Guid.NewGuid().ToString("N"));
        try
        {
            File.WriteAllText(tmp,path);
            if (File.Exists(marker)) File.Replace(tmp,marker,null); else File.Move(tmp,marker);
        }
        finally { if (File.Exists(tmp)) File.Delete(tmp); }
    }
    static void ExtractEngine(string zip,string dest)
    {
        using (var input=File.Open(zip,FileMode.Open,FileAccess.Read,FileShare.Read))
        using (var archive=new ZipArchive(input,ZipArchiveMode.Read))
        {
            foreach (string name in new[]{"Settings.config","Engine/Empty.tve3","Engine/Tuning.zip"})
                if (archive.GetEntry(name)==null) throw new IOException("Missing initialization resource: "+name);
            foreach (var entry in archive.Entries)
            {
                string name=entry.FullName;
                if (InitializationEntry(name)) continue;
                if (!name.StartsWith("Engine/",StringComparison.Ordinal) ||
                    name.Contains("\\") || name.Contains(":") ||
                    name.Split('/').Any(part=>part==".." || part=="."))
                    throw new IOException("Invalid runtime entry: "+name);
                string target=Path.GetFullPath(Path.Combine(dest,name.Replace('/','\\')));
                if (!target.StartsWith(dest+"\\",StringComparison.OrdinalIgnoreCase))
                    throw new IOException("Invalid runtime path.");
                if (name.EndsWith("/")) { Directory.CreateDirectory(target); continue; }
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                using (var source=entry.Open())
                using (var output=File.Open(target,FileMode.CreateNew,FileAccess.Write,FileShare.None))
                    source.CopyTo(output);
                File.SetLastWriteTime(target,entry.LastWriteTime.DateTime);
            }
        }
    }
    static bool IdentityMatches(string dir,string hash)
    {
        string marker=Path.Combine(dir,".payload-sha256");
        return Directory.Exists(dir) && !IsLink(dir) && File.Exists(marker) &&
            !IsLink(marker) && Same(File.ReadAllText(marker).Trim(),hash);
    }
    static bool VerifyEngine(string zip,string dir)
    {
        try
        {
            if (!Complete(dir) || !SafeTree(dir)) return false;
            using (var input=File.Open(zip,FileMode.Open,FileAccess.Read,FileShare.Read))
            using (var archive=new ZipArchive(input,ZipArchiveMode.Read))
            using (var hash=SHA256.Create())
            {
                var expected=new System.Collections.Generic.HashSet<string>(StringComparer.OrdinalIgnoreCase);
                foreach (var entry in archive.Entries)
                {
                    string name=entry.FullName;
                    if (InitializationEntry(name) || name.EndsWith("/")) continue;
                    string path=Path.GetFullPath(Path.Combine(dir,name.Replace('/','\\')));
                    if (!path.StartsWith(dir+"\\Engine\\",StringComparison.OrdinalIgnoreCase) ||
                        !expected.Add(path) || !File.Exists(path) || new FileInfo(path).Length!=entry.Length) return false;
                    byte[] a,b;
                    using (var source=entry.Open()) a=hash.ComputeHash(source);
                    using (var source=File.OpenRead(path)) b=hash.ComputeHash(source);
                    if (!a.SequenceEqual(b)) return false;
                }
                foreach (string path in Directory.GetFiles(Path.Combine(dir,"Engine"),"*",SearchOption.AllDirectories))
                    if (!expected.Contains(path) &&
                        new[]{".dll",".exe",".ax",".config"}.Contains(Path.GetExtension(path).ToLowerInvariant())) return false;
                return true;
            }
        }
        catch (Exception) { return false; }
    }
    static void RepairEngine(string zip,string dest,string hash)
    {
        using (var gate=new Mutex(false,@"Local\KodiTV.v1.control"))
        {
            bool held=false;
            try
            {
                try { held=gate.WaitOne(3000); }
                catch (AbandonedMutexException) { held=true; }
                if (!held) throw new IOException("Runtime repair deferred: close TV Configuration and Kodi.");
                var processes=EngineProcesses();
                try
                {
                    foreach (var process in processes)
                    {
                        if (process.HasExited) continue;
                        if (process.MainModule.FileName.StartsWith(dest+"\\",StringComparison.OrdinalIgnoreCase))
                            throw new IOException("Runtime repair deferred: this engine or configuration is still running.");
                    }
                }
                finally { foreach (var process in processes) process.Dispose(); }
                if (!IdentityMatches(dest,hash) || !SafeTree(dest))
                    throw new IOException("Cannot repair an unrecognised or linked runtime directory.");
                string replacement=Path.Combine(Runtime,".stage-"+Guid.NewGuid().ToString("N"));
                string damaged=Path.Combine(Runtime,".damaged-"+Guid.NewGuid().ToString("N"));
                Directory.CreateDirectory(replacement);
                try
                {
                    ExtractEngine(zip,replacement);
                    File.WriteAllText(Path.Combine(replacement,".payload-sha256"),hash);
                    WritePackagePath(replacement,zip);
                    if (!VerifyEngine(zip,replacement)) throw new IOException("Repair verification failed.");
                    Directory.Move(dest,damaged);
                    try { Directory.Move(replacement,dest); }
                    catch { Directory.Move(damaged,dest); throw; }
                    try { Directory.Delete(damaged,true); }
                    catch (IOException ex) { Log("Old damaged cache retained: "+ex.Message); }
                    catch (UnauthorizedAccessException ex) { Log("Old damaged cache retained: "+ex.Message); }
                    Log("Repaired runtime "+Path.GetFileName(dest));
                }
                finally { if (Directory.Exists(replacement)) Directory.Delete(replacement,true); }
            }
            finally { if (held) gate.ReleaseMutex(); }
        }
    }
    static string Stage()
    {
        string zip = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "runtime.dat");
        string version=File.ReadAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"runtime.version")).Trim();
        if (!VersionName(version)) throw new IOException("Invalid runtime version.");
        Directory.CreateDirectory(Runtime);
        if (IsLink(Root) || IsLink(Runtime)) throw new IOException("Runtime location cannot be a junction or symbolic link.");
        string hash;
        using (var input=File.OpenRead(zip))
        using (var sha=SHA256.Create())
            hash=BitConverter.ToString(sha.ComputeHash(input)).Replace("-","");
        string dest=Path.Combine(Runtime,version);
        // A local rebuild of the same release must never overwrite a running
        // or previously staged engine with different bytes.
        if (Directory.Exists(dest) && !IdentityMatches(dest,hash))
            dest=Path.Combine(Runtime,version+"-"+hash);
        if (!Directory.Exists(dest))
        {
            string tmp=Path.Combine(Runtime,".stage-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(tmp);
            try
            {
                ExtractEngine(zip,tmp);
                File.WriteAllText(Path.Combine(tmp,".payload-sha256"),hash);
                WritePackagePath(tmp,zip);
                if (!Complete(tmp)) throw new IOException("Incomplete runtime package.");
                try { Directory.Move(tmp,dest); }
                catch (IOException) { if (!Matches(dest,hash)) throw; }
            }
            finally { if (Directory.Exists(tmp)) Directory.Delete(tmp,true); }
        }
        if (!IdentityMatches(dest,hash)) throw new IOException("Runtime payload identity mismatch.");
        if (!VerifyEngine(zip,dest)) RepairEngine(zip,dest,hash);
        if (!Matches(dest,hash) || !VerifyEngine(zip,dest)) throw new IOException("Runtime verification failed.");
        WritePackagePath(dest,zip);
        return Path.Combine(dest,"Engine");
    }

    // An add-on update can replace runtime.dat while a previous engine is still
    // serving Kodi or finishing a recording. Use that engine's own SetupTv.
    static string SetupDirectory()
    {
        System.IO.MemoryMappedFiles.MemoryMappedFile mapping;
        try { mapping=System.IO.MemoryMappedFiles.MemoryMappedFile.OpenExisting(@"Local\MPStandalone.v1.Engine"); }
        catch (FileNotFoundException) { return Stage(); }

        using (mapping)
        using (var view=mapping.CreateViewAccessor())
        using (var host=Process.GetProcessById(view.ReadInt32(0)))
        {
            string path=host.MainModule.FileName;
            string dir=Path.GetDirectoryName(path);
            string id=Path.GetFileName(Path.GetDirectoryName(dir));
            if (host.SessionId!=Process.GetCurrentProcess().SessionId ||
                !RuntimeName(id) ||
                !Same(path,HostFile(Path.Combine(Runtime,id,"Engine"))) ||
                !Complete(Path.Combine(Runtime,id)) || host.HasExited)
                throw new IOException("Cannot locate the configuration tool for the running KodiTV engine. Check MPStandalone.Bundle.log.");
            return dir;
        }
    }

    static void Log(string message)
    {
        try
        {
            string folder=Directory.CreateDirectory(Path.Combine(Root,"Log")).FullName;
            string path=Path.Combine(folder,"MPStandalone.Bundle.log");
            if (File.Exists(path) && new FileInfo(path).Length >= 2*1024*1024)
            {
                File.Delete(path+".3");
                for (int i=2;i>=1;i--)
                    if (File.Exists(path+"."+i)) File.Move(path+"."+i,path+"."+(i+1));
                File.Move(path,path+".1");
            }
            File.AppendAllText(path,DateTime.Now+" "+message+Environment.NewLine);
        }
        catch (Exception) {}
    }
    static bool OnlyCurrentEngine(string engine)
    {
        // Fail closed if another engine or configuration process exists, or
        // if Windows does not let us establish the executable's identity.
        var processes=EngineProcesses();
        try
        {
            int active=0;
            foreach (var p in processes)
            {
                if (p.HasExited) continue;
                if (!Same(p.MainModule.FileName,HostFile(engine))) return false;
                active++;
            }
            return active==1;
        }
        catch (Exception) { return false; }
        finally { foreach (var p in processes) p.Dispose(); }
    }
    static bool KnownRuntime(string id)
    {
        return RuntimeName(id) && Complete(Path.Combine(Runtime,id));
    }
    static int Machine(string dir)
    {
        try
        {
            string path=HostFile(Path.Combine(dir,"Engine"));
            if (IsLink(path)) return 0;
            using (var input=File.OpenRead(path))
            using (var reader=new BinaryReader(input))
            {
                if (input.Length<64 || reader.ReadUInt16()!=0x5a4d) return 0;
                input.Position=60;
                int offset=reader.ReadInt32();
                if (offset<64 || offset>input.Length-6) return 0;
                input.Position=offset;
                if (reader.ReadUInt32()!=0x00004550) return 0;
                return reader.ReadUInt16();
            }
        }
        catch (Exception) { return 0; }
    }
    static void RememberGood(string engine,bool prune)
    {
        // No cleanup during --stage, failed starts, or when an old engine
        // is reused. Hold the host's own control gate while examining it.
        using (var gate=new Mutex(false,@"Local\KodiTV.v1.control"))
        {
            bool held=false;
            try
            {
                try { held=gate.WaitOne(3000); }
                catch (AbandonedMutexException) { held=true; }
                if (!held || !Same(SetupDirectory(),engine) || !OnlyCurrentEngine(engine)) return;
                if (IsLink(Root) || IsLink(Runtime)) return;
                string current=Path.GetFileName(Path.GetDirectoryName(engine));
                if (!KnownRuntime(current)) return;
                string[] old=File.Exists(History) && !IsLink(History) ? File.ReadAllLines(History) : new string[0];
                var candidates=Directory.GetDirectories(Runtime).Select(Path.GetFileName)
                    .Where(id=>KnownRuntime(id) && !Same(id,current)).ToArray();
                // Once the installed x64 engine is ready, retain only x64
                // rollback caches. An older active engine can still finish
                // its recording; the reuse path never prunes.
                bool x64=Machine(Path.Combine(Runtime,current))==0x8664;
                var eligible=candidates.Where(id=>!prune || !x64 || Machine(Path.Combine(Runtime,id))==0x8664).ToArray();
                string previous=old.FirstOrDefault(id=>eligible.Any(c=>Same(c,id)));
                if (previous==null)
                    previous=eligible.OrderByDescending(id=>Directory.GetLastWriteTimeUtc(Path.Combine(Runtime,id))).FirstOrDefault();
                string tmp=Path.Combine(Runtime,".history-"+Guid.NewGuid().ToString("N"));
                try
                {
                    File.WriteAllLines(tmp,previous==null ? new[]{current} : new[]{current,previous});
                    if (File.Exists(History)) File.Replace(tmp,History,null); else File.Move(tmp,History);
                }
                finally { if (File.Exists(tmp)) File.Delete(tmp); }
                if (!prune) return;
                foreach (string id in candidates)
                {
                    if (Same(id,previous)) continue;
                    string dir=Path.Combine(Runtime,id);
                    try
                    {
                        if (!OnlyCurrentEngine(engine) || !Complete(dir) || !SafeTree(dir) || Machine(dir)==0) continue;
                        // Rename first: an unsuccessful rename leaves the old
                        // runtime intact. Do not recursively delete a path that
                        // contains a reparse point or unknown directory name.
                        string trash=Path.Combine(Runtime,".obsolete-"+Guid.NewGuid().ToString("N"));
                        Directory.Move(dir,trash);
                        Directory.Delete(trash,true);
                        Log("Removed obsolete runtime "+id);
                    }
                    catch (IOException ex) { Log("Deferred obsolete runtime "+id+": "+ex.Message); }
                    catch (UnauthorizedAccessException ex) { Log("Deferred obsolete runtime "+id+": "+ex.Message); }
                }
            }
            catch (Exception ex) { Log("Runtime housekeeping deferred: "+ex.Message); }
            finally { if (held) gate.ReleaseMutex(); }
        }
    }

    static Process Run(string dir,string exe,string args)
    {
        return Process.Start(new ProcessStartInfo(Path.Combine(dir,exe),args)
            { WorkingDirectory=dir,UseShellExecute=false,CreateNoWindow=true });
    }

    [STAThread]
    static int Main(string[] args)
    {
        bool setup=args.Length==1 && args[0]=="--setup";
        try
        {
            if (args.Length!=1) return 5;
            using (var gate=new Mutex(false,@"Local\MPStandalone.v2.Bundle"))
            {
                bool held=false;
                try
                {
                    try { held=gate.WaitOne(180000); }
                    catch (AbandonedMutexException) { held=true; }
                    if (!held) return 4;
                    string dir=setup ? SetupDirectory() : Stage();
                    if (args[0]=="--stage") return 0;
                    if (setup)
                    {
                        using (Run(dir,Path.GetFileName(SetupFile(dir)),"--from-addon")) return 0;
                    }
                    if (args[0]!="--start") return 5;
                    int rc;
                    using (var child=Run(dir,"MPStandalone.exe","--addon-start"))
                    {
                        if (!child.WaitForExit(145000)) return 4;
                        rc=child.ExitCode;
                    }
                    if (rc>65536 && rc<=65536+65535)
                        RememberGood(dir,true);
                    else if (rc>131072 && rc<=131072+65535)
                    {
                        try { RememberGood(SetupDirectory(),false); }
                        catch (Exception ex) { Log("Deferred runtime history: "+ex.Message); }
                    }
                    return rc;
                }
                finally { if (held) gate.ReleaseMutex(); }
            }
        }
        catch (Exception ex)
        {
            if (setup) MessageBox.Show(ex.Message,"KodiTV");
            Log(ex.ToString());
            return 1;
        }
    }
}
