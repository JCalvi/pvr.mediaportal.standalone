// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Diagnostics;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Threading;
using System.Windows.Forms;

static class Bundle
{
    static readonly string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MPStandalone");
    static string Stage()
    {
        string zip = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "runtime.dat");
        string id;
        using (var input=File.OpenRead(zip))
        using (var hash=SHA256.Create())
            id=BitConverter.ToString(hash.ComputeHash(input)).Replace("-","");
        string dest=Path.Combine(Root,"Runtime",id);
        if (!Directory.Exists(dest))
        {
            string tmp=dest+"-"+Guid.NewGuid().ToString("N");
            Directory.CreateDirectory(tmp);
            try
            {
                ZipFile.ExtractToDirectory(zip,tmp);
                try { Directory.Move(tmp,dest); }
                catch (IOException) { if (!Directory.Exists(dest)) throw; }
            }
            finally { if (Directory.Exists(tmp)) Directory.Delete(tmp,true); }
        }
        return Path.Combine(dest,"Engine");
    }

    // An add-on update can replace runtime.dat while a previous engine is still
    // serving Kodi or finishing a recording. Use that engine's own SetupTv.
    static string SetupDirectory()
    {
        System.IO.MemoryMappedFiles.MemoryMappedFile mapping;
        try { mapping=System.IO.MemoryMappedFiles.MemoryMappedFile.OpenExisting(@"Local\MPStandalone.v1.Engine"); }
        catch (FileNotFoundException) { return Stage(); } // Standalone Configure.cmd

        using (mapping)
        using (var view=mapping.CreateViewAccessor())
        using (var host=Process.GetProcessById(view.ReadInt32(0)))
        {
            string path=host.MainModule.FileName;
            string dir=Path.GetDirectoryName(path);
            string id=Path.GetFileName(Path.GetDirectoryName(dir));
            if (host.SessionId!=Process.GetCurrentProcess().SessionId ||
                !System.Text.RegularExpressions.Regex.IsMatch(id, "^[0-9A-Fa-f]{64}$") ||
                !String.Equals(path,Path.Combine(Root,"Runtime",id,"Engine","KodiTV.exe"),StringComparison.OrdinalIgnoreCase) ||
                !File.Exists(Path.Combine(dir,"SetupTv.exe")) || host.HasExited)
                throw new IOException("Cannot locate the configuration tool for the running KodiTV engine. Check Bundle.log.");
            return dir;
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
            string dir=setup ? SetupDirectory() : Stage();
            if (args[0]=="--stage") return 0;
            if (setup)
            {
                using (Run(dir,"SetupTv.exe","--from-addon")) return 0;
            }
            if (args[0]!="--start") return 5;
            using (var child=Run(dir,"KodiTV.exe","--addon-start"))
            {
                if (!child.WaitForExit(145000)) return 4;
                return child.ExitCode;
            }
        }
        catch (Exception ex)
        {
            if (setup) MessageBox.Show(ex.Message,"KodiTV");
            try { Directory.CreateDirectory(Path.Combine(Root,"Log"));
                  File.AppendAllText(Path.Combine(Root,"Log","Bundle.log"),DateTime.Now+" "+ex+Environment.NewLine); }
            catch (Exception) {}
            return 1;
        }
    }
}
