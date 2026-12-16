// CI-only probe; never installed with the Kodi add-on.
using System;
using System.IO;
using System.Reflection;
using TvControl;
class ModernProbe
{
    static int Main(string[] args)
    {
        if(Environment.Version.Major!=4 || typeof(object).Assembly.GetName().Name!="mscorlib" || !Environment.Is64BitProcess)
            throw new Exception("Expected Windows Framework CLR x64.");
        if(args[0]=="controller")
        {
            if(!RemoteControl.IsConnected || RemoteControl.Instance.Cards<0)
                throw new Exception("Named pipe unavailable.");
            string db,provider;
            RemoteControl.Instance.GetDatabaseConnectionString(out db,out provider);
            if(provider!="SQLite" || !db.Contains("MP2TVE_3.s3db"))
                throw new Exception("Invalid controller database.");
            Console.WriteLine("Real Framework named-pipe controller responded.");
        }
        else if(args[0]=="setup-directory")
        {
            var a=Assembly.LoadFrom(Path.GetFullPath(args[1]));
            var m=a.GetType("Bundle").GetMethod("SetupDirectory",BindingFlags.NonPublic|BindingFlags.Static);
            string path=(string)m.Invoke(null,null);
            if(!String.Equals(path,args[2],StringComparison.OrdinalIgnoreCase))
                throw new Exception("Wrong configuration runtime "+path);
        }
        else return 2;
        return 0;
    }
}
