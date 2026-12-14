using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.Remoting.Channels;
using System.Runtime.Remoting.Channels.Tcp;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;

namespace KodiTV
{
    // The RTSP address is independent of the private TV control connection.
    internal static class LocalNetwork
    {
        // TVE3 otherwise creates a wildcard callback server as soon as a client
        // first accesses RemoteControl.Instance. Configure the pinned library
        // before any setup or service worker touches the controller.
        internal static void BindCallbacks()
        {
            var field = typeof(TvControl.RemoteControl).GetField("_callbackChannel", BindingFlags.NonPublic | BindingFlags.Static);
            if (field == null || field.FieldType != typeof(TcpChannel))
                throw new InvalidOperationException("Unexpected TvControl callback implementation.");
            if (field.GetValue(null) != null)
                throw new InvalidOperationException("TvControl callbacks already active.");
            var properties = new Hashtable {
                {"name", "tcp"}, {"port", 0},
                {"bindTo", "127.0.0.1"}, {"machineName", "127.0.0.1"},
                {"timeout", TvControl.RemoteControl.TimeOut}
            };
            var provider = new BinaryServerFormatterSinkProvider();
            provider.TypeFilterLevel = System.Runtime.Serialization.Formatters.TypeFilterLevel.Full;
            var channel = new TcpChannel(properties, null, provider);
            ChannelServices.RegisterChannel(channel, false);
            field.SetValue(null, channel);
        }

        internal static IEnumerable<IPAddress> StreamingAddresses()
        {
            var addresses = new HashSet<IPAddress>();
            try
            {
                foreach (NetworkInterface adapter in NetworkInterface.GetAllNetworkInterfaces())
                {
                    if (adapter.OperationalStatus != OperationalStatus.Up) continue;
                    try
                    {
                        foreach (var entry in adapter.GetIPProperties().UnicastAddresses)
                        {
                            var address = entry.Address;
                            if (address.AddressFamily == AddressFamily.InterNetwork && !IPAddress.IsLoopback(address))
                                addresses.Add(address);
                        }
                    }
                    catch (NetworkInformationException) { } // Adapter disconnected during enumeration.
                }
            }
            catch (NetworkInformationException) { } // Local playback remains available.
            return addresses;
        }
    }
}
