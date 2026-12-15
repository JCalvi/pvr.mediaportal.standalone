using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using TvLibrary.Log;

namespace TVServerKodi
{
    // Local-only transport. Stop the accepting socket and close client sockets
    // to unblock reads; do not abort workers executing TV engine commands.
    class Listener
    {
        private readonly int port;
        private readonly object lifecycle = new object();
        private readonly object clientsGate = new object();
        private readonly Dictionary<Thread, TcpClient> clients = new Dictionary<Thread, TcpClient>();
        private TcpListener tcpListener;
        private Mutex cmdMutex;
        private volatile bool stopme;
        private Thread listenThread;
        private int nextClient;

        public Listener() : this(9596) {}
        public Listener(int listenport) { port = listenport; }

        public bool StartListening()
        {
            lock (lifecycle)
            {
                if (listenThread != null) return false;
                stopme = false;
                try
                {
                    tcpListener = new TcpListener(IPAddress.Loopback, port);
                    tcpListener.ExclusiveAddressUse = true;
                    tcpListener.Start();
                    cmdMutex = new Mutex();
                    listenThread = new Thread(ListenForClients);
                    listenThread.Start();
                    return true;
                }
                catch (Exception e)
                {
                    Log.Error("TVServerKodi: StartListening failed: " + e);
                    tcpListener?.Stop();
                    cmdMutex?.Dispose();
                    cmdMutex = null;
                    listenThread = null;
                    return false;
                }
            }
        }

        private static void JoinWorker(Thread thread, Stopwatch elapsed)
        {
            int remaining = Math.Max(0, 10000 - (int)Math.Min(10000L, elapsed.ElapsedMilliseconds));
            if (thread == Thread.CurrentThread || !thread.Join(remaining))
                throw new TimeoutException("TVServerKodi worker did not stop; retaining active resources.");
        }

        public void Stop()
        {
            lock (lifecycle)
            {
                if (listenThread == null) return;
                stopme = true;
                var elapsed = Stopwatch.StartNew();
                tcpListener.Stop();
                JoinWorker(listenThread, elapsed);
                KeyValuePair<Thread, TcpClient>[] active;
                lock (clientsGate)
                {
                    active = new KeyValuePair<Thread, TcpClient>[clients.Count];
                    ((ICollection<KeyValuePair<Thread, TcpClient>>)clients).CopyTo(active, 0);
                }
                foreach (var entry in active) entry.Value.Close();
                foreach (var entry in active) JoinWorker(entry.Key, elapsed);
                cmdMutex.Dispose();
                cmdMutex = null;
                listenThread = null;
            }
        }

        public void ListenForClients()
        {
            try
            {
                while (!stopme)
                {
                    TcpClient client = tcpListener.AcceptTcpClient();
                    if (stopme) { client.Close(); break; }
                    int id = ++nextClient;
                    Thread worker = new Thread(() =>
                    {
                        try
                        {
                            new ConnectionHandler(client, cmdMutex, id).HandleConnection();
                        }
                        catch (Exception e)
                        {
                            Log.Debug("TVServerKodi: Client worker ended: " + e);
                        }
                        finally
                        {
                            client.Close();
                            lock (clientsGate) clients.Remove(Thread.CurrentThread);
                        }
                    });
                    lock (clientsGate)
                    {
                        clients.Add(worker, client);
                        try { worker.Start(); }
                        catch
                        {
                            clients.Remove(worker);
                            client.Close();
                            throw;
                        }
                    }
                }
            }
            catch (SocketException) when (stopme) {}
            catch (ObjectDisposedException) when (stopme) {}
            catch (Exception e)
            {
                Log.Error("TVServerKodi: ListenForClients failed: " + e);
            }
        }
    }
}
