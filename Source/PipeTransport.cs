// SPDX-License-Identifier: GPL-3.0-or-later
// Local TV controller transport. No CLR object activation or BinaryFormatter on the wire.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Linq;
using System.Runtime.Serialization;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Threading;
using System.Xml;
using TvLibrary.Interfaces;
using TvLibrary.Channels;
using TvLibrary.Implementations;
using TvLibrary.Implementations.DVB;

namespace TvControl
{
    internal static class PipeWire
    {
        internal const int Limit=8*1024*1024;
        internal const int Magic=0x3153504d; // MPS1, versioned framing
        internal static readonly string Name="MPStandalone.Control.v1."+WindowsIdentity.GetCurrent().User.Value+"."+Process.GetCurrentProcess().SessionId;
        // Fixed value types, never accept a CLR type name supplied by a peer.
        static readonly Type[] Known={
            typeof(User),typeof(VirtualCard),typeof(DVBTChannel),typeof(DVBCChannel),
            typeof(DVBSChannel),typeof(ATSCChannel),typeof(DVBIPChannel),typeof(AnalogChannel),
            typeof(RadioWebStreamChannel),typeof(DVBAudioStream),typeof(AnalogAudioStream),
            typeof(VideoStream),typeof(CiMenu),typeof(CiMenuEntry)
        };
        static DataContractSerializer Serializer(Type type)
        {
            return new DataContractSerializer(type,Known,262144,false,false,null);
        }
        internal static void Write<T>(BinaryWriter w,T value)
        {
            // The object tickets are internal controller objects; only direct
            // in-process calls can carry them. CI registers the server itself.
            Type t=typeof(T);
            if(t==typeof(object)||t==typeof(ICiMenuCallbacks))
            {
                if((object)value!=null) throw new NotSupportedException("Local-only controller argument.");
                w.Write(0); return;
            }
            if(t==typeof(EventArgs))
            {
                if((object)value!=null && value.GetType()!=typeof(EventArgs))
                    throw new NotSupportedException("Unsupported event argument.");
                w.Write((object)value==null?0:1); return;
            }
            using(var m=new MemoryStream())
            {
                using(var x=XmlDictionaryWriter.CreateBinaryWriter(m,null,null,false))
                { Serializer(t).WriteObject(x,value); x.Flush(); }
                if(m.Length>Limit) throw new IOException("TV control value too large.");
                w.Write((int)m.Length); w.Write(m.ToArray());
            }
        }
        internal static T Read<T>(BinaryReader r)
        {
            Type t=typeof(T);
            int n=r.ReadInt32();
            if(t==typeof(object)||t==typeof(ICiMenuCallbacks))
            {
                if(n!=0) throw new InvalidDataException("Local-only controller argument.");
                return default(T);
            }
            if(t==typeof(EventArgs))
            {
                if(n!=0 && n!=1) throw new InvalidDataException("Invalid event argument.");
                return n==0?default(T):(T)(object)EventArgs.Empty;
            }
            if(n<=0||n>Limit||n>r.BaseStream.Length-r.BaseStream.Position)
                throw new InvalidDataException("Invalid TV control value length.");
            var q=new XmlDictionaryReaderQuotas();
            q.MaxDepth=32; q.MaxArrayLength=262144; q.MaxStringContentLength=1024*1024;
            q.MaxBytesPerRead=4096; q.MaxNameTableCharCount=65536;
            using(var x=XmlDictionaryReader.CreateBinaryReader(r.ReadBytes(n),q))
                return (T)Serializer(t).ReadObject(x,true);
        }
        internal static byte[] ReadFrame(Stream stream)
        {
            var r=new BinaryReader(stream,System.Text.Encoding.UTF8,true);
            if(r.ReadInt32()!=Magic) throw new InvalidDataException("Unsupported TV control protocol.");
            int n=r.ReadInt32();
            if(n<0||n>Limit) throw new InvalidDataException("Invalid TV control frame.");
            byte[] data=r.ReadBytes(n);
            if(data.Length!=n) throw new EndOfStreamException();
            return data;
        }
        internal static void SendFrame(Stream stream,MemoryStream data)
        {
            if(data.Length>Limit) throw new IOException("TV control frame too large.");
            var w=new BinaryWriter(stream,System.Text.Encoding.UTF8,true);
            w.Write(Magic); w.Write((int)data.Length);
            w.Write(data.GetBuffer(),0,(int)data.Length); w.Flush();
        }
        internal static void End(BinaryReader r)
        {
            if(r.BaseStream.Position!=r.BaseStream.Length) throw new InvalidDataException("Trailing TV control data.");
        }
    }

    internal sealed class PipeRequest : IDisposable
    {
        readonly MemoryStream data=new MemoryStream();
        internal readonly BinaryWriter Writer;
        internal PipeRequest(int op)
        {
            Writer=new BinaryWriter(data);
            Writer.Write(op);
        }
        internal BinaryReader Send()
        {
            Writer.Flush();
            using(var pipe=new NamedPipeClientStream(".",PipeWire.Name,PipeDirection.InOut,
                PipeOptions.Asynchronous,TokenImpersonationLevel.Identification))
            {
                pipe.Connect(5000);
                // Dispose cancels a stuck read/write. Long tuner scans are permitted.
                using(var timeout=new Timer(_=>{try{pipe.Dispose();}catch{}},null,600000,Timeout.Infinite))
                {
                    PipeWire.SendFrame(pipe,data);
                    var response=new BinaryReader(new MemoryStream(PipeWire.ReadFrame(pipe),false));
                    try
                    {
                        if(!response.ReadBoolean())
                            throw new IOException("TV controller: "+PipeWire.Read<string>(response));
                        return response;
                    }
                    catch { response.Dispose(); throw; }
                }
            }
        }
        public void Dispose(){Writer.Dispose();}
    }

    public sealed class PipeControllerServer : IDisposable
    {
        readonly IController target;
        readonly object gate=new object();
        readonly HashSet<NamedPipeServerStream> pipes=new HashSet<NamedPipeServerStream>();
        readonly Queue<KeyValuePair<long,byte[]>> events=new Queue<KeyValuePair<long,byte[]>>();
        readonly Thread listener;
        long sequence;
        bool stopped;
        readonly Semaphore slots=new Semaphore(8,8);
        public PipeControllerServer(IController target)
        {
            this.target=target;
            var first=Create();
            target.OnCiMenu+=OnMenu;
            listener=new Thread(()=>Listen(first)){IsBackground=true,Name="MPStandalone pipe listener"};
            listener.Start();
        }
        NamedPipeServerStream Create()
        {
            var security=new PipeSecurity();
            security.SetAccessRuleProtection(true,false);
            // Reject SMB/network access, even if a remote peer has the same credentials.
            security.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.NetworkSid,null),
                PipeAccessRights.FullControl,AccessControlType.Deny));
            security.AddAccessRule(new PipeAccessRule(WindowsIdentity.GetCurrent().User,
                PipeAccessRights.FullControl,AccessControlType.Allow));
            return new NamedPipeServerStream(PipeWire.Name,PipeDirection.InOut,9,
                PipeTransmissionMode.Byte,PipeOptions.Asynchronous,65536,65536,security);
        }
        void Listen(NamedPipeServerStream next)
        {
            while(true)
            {
                lock(gate)
                {
                    if(stopped){next.Dispose();return;}
                    pipes.Add(next);
                }
                try{next.WaitForConnection();}
                catch
                {
                    lock(gate){pipes.Remove(next);if(stopped)return;}
                    next.Dispose();return;
                }
                var connected=next;
                if(slots.WaitOne(0))
                    ThreadPool.QueueUserWorkItem(_=>Serve(connected));
                else
                {
                    lock(gate)pipes.Remove(connected);
                    connected.Dispose();
                }
                lock(gate)
                {
                    if(stopped)return;
                    try{next=Create();}
                    catch(Exception ex){Trace.WriteLine(ex);return;}
                }
            }
        }
        void OnMenu(CiMenu menu)
        {
            // Snapshot the value now; the native CAM may change the menu later.
            try
            {
                using(var m=new MemoryStream())
                using(var w=new BinaryWriter(m))
                {
                    PipeWire.Write(w,menu);w.Flush();
                    if(m.Length>256*1024)return;
                    lock(gate)
                    {
                        events.Enqueue(new KeyValuePair<long,byte[]>(++sequence,m.ToArray()));
                        while(events.Count>32)events.Dequeue();
                    }
                }
            }
            catch(Exception ex){Trace.WriteLine(ex);}
        }
        void Serve(NamedPipeServerStream pipe)
        {
            try
            {
                using(var timeout=new Timer(_=>{try{pipe.Dispose();}catch{}},null,600000,Timeout.Infinite))
                using(var r=new BinaryReader(new MemoryStream(PipeWire.ReadFrame(pipe),false)))
                using(var output=new MemoryStream())
                using(var w=new BinaryWriter(output))
                {
                    try
                    {
                        int op=r.ReadInt32(); w.Write(true);
                        if(op==-1)PipeWire.End(r);
                        else if(op==-2){PipeWire.End(r);lock(gate)w.Write(sequence);}
                        else if(op==-3)
                        {
                            long after=r.ReadInt64();PipeWire.End(r);
                            lock(gate)
                            {
                                var list=events.Where(e=>e.Key>after).Take(16).ToArray();
                                w.Write(list.Length);
                                foreach(var e in list){w.Write(e.Key);w.Write(e.Value);}
                            }
                        }
                        else GeneratedController.Dispatch(target,op,r,w);
                    }
                    catch(Exception ex)
                    {
                        output.SetLength(0);output.Position=0;w.Write(false);
                        string message=ex.Message??"Operation failed.";
                        PipeWire.Write(w,message.Length>2048?message.Substring(0,2048):message);
                    }
                    w.Flush();PipeWire.SendFrame(pipe,output);
                }
            }
            catch(Exception ex){Trace.WriteLine(ex);}
            finally
            {
                lock(gate)pipes.Remove(pipe);
                pipe.Dispose();slots.Release();
            }
        }
        public void Dispose()
        {
            target.OnCiMenu-=OnMenu;
            lock(gate)
            {
                stopped=true;
                foreach(var p in pipes.ToArray())try{p.Dispose();}catch{}
            }
            listener.Join(2000);
            // An already dispatched tuner operation can finish on its own thread.
        }
    }

    internal static class PipeEvents
    {
        static readonly object Gate=new object();
        static CiMenuCallback handlers;
        static Timer timer;
        static long cursor;
        static int polling;
        internal static void Add(CiMenuCallback h)
        {
            lock(Gate)
            {
                if(handlers==null)
                {
                    using(var q=new PipeRequest(-2))
                    using(var r=q.Send()){cursor=r.ReadInt64();PipeWire.End(r);}
                    timer=new Timer(Poll,null,100,250);
                }
                handlers+=h;
            }
        }
        internal static void Remove(CiMenuCallback h)
        {
            lock(Gate)
            {
                handlers-=h;
                if(handlers==null && timer!=null){timer.Dispose();timer=null;}
            }
        }
        static void Poll(object ignored)
        {
            if(Interlocked.Exchange(ref polling,1)!=0)return;
            try
            {
                long after;lock(Gate){if(handlers==null)return;after=cursor;}
                using(var q=new PipeRequest(-3))
                {
                    q.Writer.Write(after);
                    using(var r=q.Send())
                    {
                        int n=r.ReadInt32();if(n<0||n>16)throw new InvalidDataException();
                        for(int i=0;i<n;i++)
                        {
                            long seq=r.ReadInt64();
                            var menu=PipeWire.Read<CiMenu>(r);
                            CiMenuCallback h;
                            lock(Gate){cursor=seq;h=handlers;}
                            if(h!=null)foreach(CiMenuCallback callback in h.GetInvocationList())
                                try{callback(menu);}catch(Exception ex){Trace.WriteLine(ex);}
                        }
                        PipeWire.End(r);
                    }
                }
            }
            catch(Exception ex){Trace.WriteLine(ex);}
            finally{Interlocked.Exchange(ref polling,0);}
        }
    }
}
