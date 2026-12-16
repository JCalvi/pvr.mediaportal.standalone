using System;
using System.Net;
using TvLibrary.Interfaces;
namespace TvControl
{
    // Source-compatible TVE3 facade; only the transport is replaced.
    public class RemoteControl
    {
        public const string InitializedEventName=@"Global\MPTVServiceInitializedEvent";
        public delegate void RemotingDisconnectedDelegate();
        public delegate void RemotingConnectedDelegate();
        public static event RemotingDisconnectedDelegate OnRemotingDisconnected;
        public static event RemotingConnectedDelegate OnRemotingConnected;
        static volatile IController local;
        static readonly IController proxy=new GeneratedController();
        static bool connected;
        public static void AttachLocal(IController controller){local=controller;}
        // Upstream 1.39 registers its in-process controller through this setter.
        public static IController InstanceLocal {set{AttachLocal(value);}}
        public static void Clear(){connected=false;}
        public static string HostName {get{return "127.0.0.1";}set{/* standalone only */}}
        public static int TimeOut {get;set;}
        public static bool UseIncreasedTimeoutForInitialConnection {get;set;}
        public static IPAddress GetIP4Addresses(){return IPAddress.Loopback;}
        public static bool IsConnected
        {
            get
            {
                bool ok=local!=null;
                if(!ok)
                    try{using(var q=new PipeRequest(-1))using(var r=q.Send()){PipeWire.End(r);ok=true;}}
                    catch{ok=false;}
                if(ok!=connected)
                {
                    connected=ok;
                    if(ok){var h=OnRemotingConnected;if(h!=null)h();}
                    else{var h=OnRemotingDisconnected;if(h!=null)h();}
                }
                return ok;
            }
        }
        public static IController Instance {get{return local??proxy;}}
        public static void RegisterCiMenuCallbacks(CiMenuCallbackSink sink)
        {Instance.OnCiMenu+=sink.FireCiMenuCallback;}
        public static void UnRegisterCiMenuCallbacks(CiMenuCallbackSink sink)
        {Instance.OnCiMenu-=sink.FireCiMenuCallback;}
    }
}
