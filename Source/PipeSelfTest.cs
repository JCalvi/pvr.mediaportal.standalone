// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.Threading;
using TvControl;
using TvLibrary.Interfaces;
using TvLibrary.Channels;
class PipeSelfTest
{
    static void Require(bool value,string what){if(!value)throw new Exception(what);}
    static int Main()
    {
        using(var server=new PipeControllerServer(new PipeTestController()))
        {
            var c=new GeneratedController();
            Require(RemoteControl.IsConnected && c.Cards==42,"pipe connection");
            string db,provider;c.GetDatabaseConnectionString(out db,out provider);
            Require(db=="test-db" && provider=="SQLite","out parameters");
            IUser user=new User("test",false,2);
            Require(c.CurrentDbChannel(ref user)==123 && user.CardId==7 && user.Name=="test","ref user");
            IChannel channel=new DVBTChannel(){Name="test",Frequency=650000};
            var found=c.Scan(0,channel);
            Require(found.Length==1 && found[0] is DVBTChannel && found[0].Name=="test","polymorphic channel");
            using(var received=new ManualResetEvent(false))
            {
                CiMenuCallback h=menu=>{if(menu!=null)received.Set();};
                c.OnCiMenu+=h;
                Require(c.EnterCiMenu(0) && received.WaitOne(10000),"CI callback");
                c.OnCiMenu-=h;
            }
        }
        Require(!RemoteControl.IsConnected,"closed pipe");
        Console.WriteLine("Named pipe self-test passed: calls, out/ref, channel values, CI events and shutdown");
        return 0;
    }
}
