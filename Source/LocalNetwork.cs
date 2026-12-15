using System;
using System.Collections.Generic;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;

namespace KodiTV
{
    // The RTSP address is independent of the private TV control connection.
    internal static class LocalNetwork
    {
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
