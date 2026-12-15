// Exercise the compiled x64 TVLibrary without a physical tuner or a vendor DLL.
using System;
using System.Reflection;
using System.Runtime.CompilerServices;

class CheckKnc
{
    static void Main()
    {
        Type api = Assembly.LoadFrom("TVLibrary.dll").GetType("TvLibrary.Implementations.DVB.KNCAPI", true);
        const BindingFlags flags = BindingFlags.NonPublic | BindingFlags.Static;
        var probe = api.GetMethod("CanProbeName", flags);
        var loaded = (Lazy<bool>)api.GetField("available", flags).GetValue(null);
        if ((bool)probe.Invoke(null, new object[] { "Hauppauge DVB-T" }) || loaded.IsValueCreated)
            throw new Exception("Unrelated tuner attempted to load KNC");
        if ((bool)probe.Invoke(null, new object[] { "KNC BDA DVB-T" }) || !loaded.IsValueCreated)
            throw new Exception("KNC probe should fall back without its helper");
        // A rejected tuner has no CI session. CloseCI used to call the missing DLL here.
        api.GetMethod("CloseCI").Invoke(RuntimeHelpers.GetUninitializedObject(api), null);
        Console.WriteLine("KNC test passed: unrelated tuner, missing helper, inactive CI cleanup");
    }
}
