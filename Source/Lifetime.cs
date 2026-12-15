using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

namespace KodiTV
{
    internal static class Lifetime
    {
        const string Prefix = @"Local\KodiTV.v1.";
        internal static readonly EventWaitHandle Stop = Event("stop");
        internal static readonly EventWaitHandle Ready = Event("ready");
        static readonly EventWaitHandle Hold = Event("hold");
        static readonly EventWaitHandle Draining = Event("recording");
        static readonly EventWaitHandle Resume = Event("resume");

        static EventWaitHandle Event(string name)
        {
            return new EventWaitHandle(false, EventResetMode.ManualReset, Prefix+name);
        }

        static bool Running()
        {
            Mutex mutex;
            if (!Mutex.TryOpenExisting(@"Local\JCalviKodiTVTrial", out mutex)) return false;
            mutex.Dispose();
            return true;
        }

        static Process CurrentHost()
        {
            try
            {
                using (var map = System.IO.MemoryMappedFiles.MemoryMappedFile.OpenExisting(@"Local\MPStandalone.v1.Engine"))
                using (var view = map.CreateViewAccessor())
                    return Process.GetProcessById(view.ReadInt32(0));
            }
            catch (FileNotFoundException) { return null; }
            catch (ArgumentException) { return null; }
        }

        internal static int Control(string action)
        {
            using (var gate = new Mutex(false, Prefix+"control"))
            {
                try { if (!gate.WaitOne(30000)) return 2; }
                catch (AbandonedMutexException) { }
                try
                {
                    if (action == "--stop" || action == "--release")
                    {
                        if (!Running()) return 0;
                        if (action == "--release") Hold.Reset();
                        if (Hold.WaitOne(0)) return 0;
                        using (var host = CurrentHost())
                        {
                            Stop.Set();
                            for (int i=0; i<300; i++)
                            {
                                if (host != null ? host.HasExited : !Running()) return 0;
                                if (Draining.WaitOne(100)) return 0;
                            }
                            return 3;
                        }
                    }
                    // A quick Kodi restart can overlap the previous shutdown.
                    for (int i=0; i<100 && Running() && !Ready.WaitOne(50); ++i) { }
                    if (Running())
                    {
                        if (!Ready.WaitOne(0)) return 2;
                        if (action == "--keep") Hold.Set();
                        Stop.Reset();
                        Resume.Set();
                        return 0;
                    }
                    Ready.Reset();
                    Stop.Reset();
                    Resume.Reset();
                    Draining.Reset();
                    if (action == "--keep") Hold.Set(); else Hold.Reset();
                    var info = new ProcessStartInfo(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "MPStandalone.exe"), "--background");
                    info.UseShellExecute = false;
                    info.CreateNoWindow = true;
                    using (var child = Process.Start(info))
                    {
                        for (int i=0; i<1100; i++)
                        {
                            if (child.HasExited) return 1;
                            if (Ready.WaitOne(100)) return 0;
                        }
                        Hold.Reset();
                        Stop.Set();
                        return 4;
                    }
                }
                finally { gate.ReleaseMutex(); }
            }
        }

        [DllImport("kernel32.dll")]
        static extern uint SetThreadExecutionState(uint flags);

        static bool IsRecording(Func<bool> query)
        {
            try { return query(); }
            catch (Exception e)
            {
                FileLog.Write("Host","Recording status unavailable. Delaying shutdown.",e);
                return true;
            }
        }

        internal static void FinishRecordings(Thread worker, Func<bool> query)
        {
            while (worker.IsAlive && IsRecording(query))
            {
                SetThreadExecutionState(1);
                Thread.Sleep(2000);
            }
        }

        internal static void Wait(Thread worker, bool hidden, Func<bool> query)
        {
            var missing = Stopwatch.StartNew();
            bool seen = false, closing = false;
            Ready.Set();
            try
            {
                while (worker.IsAlive)
                {
                    if (Resume.WaitOne(0))
                    {
                        Resume.Reset();
                        closing = seen = false;
                        missing.Restart();
                        Draining.Reset();
                    }
                    if (Stop.WaitOne(0)) closing = true;
                    if (!hidden && !Console.IsInputRedirected && Console.KeyAvailable &&
                        Console.ReadKey(true).Key == ConsoleKey.Enter) closing = true;
                    if (hidden && !closing && !Hold.WaitOne(0))
                    {
                        var processes = Process.GetProcessesByName("Kodi");
                        if (processes.Length != 0)
                        {
                            seen = true;
                            missing.Restart();
                        }
                        foreach (var process in processes) process.Dispose();
                        if (missing.Elapsed.TotalSeconds >= (seen ? 15 : 120)) closing = true;
                    }
                    bool recording = IsRecording(query);
                    if (recording || Hold.WaitOne(0)) SetThreadExecutionState(1);
                    if (closing)
                    {
                        if (!recording && !Hold.WaitOne(0)) break;
                        if (!Draining.WaitOne(0)) FileLog.Write("Host","Waiting for active recording to finish.",null);
                        Draining.Set();
                    }
                    if (closing) Resume.WaitOne(1000);
                    else Stop.WaitOne(hidden ? 1000 : 250);
                }
            }
            finally { Ready.Reset(); Draining.Reset(); }
        }
    }
}
