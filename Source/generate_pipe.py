"""Generate a closed, strongly typed pipe protocol from the pinned IController contract."""
import re
from pathlib import Path

def split_args(text):
    if not text.strip(): return []
    depth=0; start=0; result=[]
    for i,ch in enumerate(text):
        if ch=='<': depth+=1
        elif ch=='>': depth-=1
        elif ch==',' and depth==0:
            result.append(text[start:i].strip()); start=i+1
    result.append(text[start:].strip())
    out=[]
    for p in result:
        m=re.fullmatch(r'(?:(ref|out) )?(.+) (\w+)',p)
        if not m: raise ValueError('Unexpected controller argument '+p)
        out.append((m[1] or '',m[2],m[3]))
    return out

def generate(contract, output, fake):
    text=contract.read_text(encoding='utf-8-sig')
    text=re.sub(r'//[^\n]*|/\*.*?\*/|^\s*#(?:end)?region[^\n]*','',text,flags=re.M|re.S)
    body=text.split('public interface IController',1)[1].strip()
    body=' '.join(body[1:body.rfind('}',0,body.rfind('}'))].split())
    pattern=re.compile(r'(?:event (?P<eventtype>\w+) (?P<eventname>\w+);|(?P<ret>[\w.<>,\[\] ]+?) (?P<name>\w+)\s*(?:\((?P<args>[^)]*)\);|\{\s*get;\s*(?P<setter>set;)?\s*\}))\s*')
    entries=[]; pos=0
    while pos<len(body):
        m=pattern.match(body,pos)
        if not m: raise ValueError('Unparsed IController signature: '+body[pos:pos+120])
        pos=m.end()
        if m['eventtype']:
            if (m['eventtype'],m['eventname'])!=('CiMenuCallback','OnCiMenu'): raise ValueError('Unknown controller event')
            continue
        entries.append((m['ret'],m['name'],None if m['args'] is None else split_args(m['args']),bool(m['setter'])))
    if len(entries)<100: raise ValueError('Incomplete controller contract')
    head='// Generated from the pinned GPL IController interface. Do not edit.\nusing System;\nusing System.IO;\nusing System.Collections.Generic;\nusing TvLibrary.Interfaces;\nusing TvLibrary.Epg;\nusing TvLibrary.Streaming;\nnamespace TvControl {\n'
    proxy=[head,'public sealed class GeneratedController : IController {','public event CiMenuCallback OnCiMenu { add { PipeEvents.Add(value); } remove { PipeEvents.Remove(value); } }']
    dispatch=['public static void Dispatch(IController target,int op,BinaryReader r,BinaryWriter w) { switch(op) {']
    test=[head,'public sealed class PipeTestController : IController {','public event CiMenuCallback OnCiMenu;']
    op=0
    def method(ret,name,args,call):
        nonlocal op
        op+=1
        client=['using(var q=new PipeRequest('+str(op)+')) {']
        server=['case '+str(op)+': {']
        for mode,t,n in args:
            if mode!='out':
                client.append('PipeWire.Write(q.Writer,'+n+');')
                server.append(t+' '+n+'=PipeWire.Read<'+t+'>(r);')
            else: server.append(t+' '+n+';')
        client.append('using(var response=q.Send()) {')
        server.append('PipeWire.End(r);')
        if ret=='void': server.append(call+';')
        else:
            server.append('var result='+call+';')
            server.append('PipeWire.Write(w,result);')
            client.append('var result=PipeWire.Read<'+ret+'>(response);')
        for mode,t,n in args:
            if mode in ('ref','out'):
                server.append('PipeWire.Write(w,'+n+');')
                client.append(n+'=PipeWire.Read<'+t+'>(response);')
        client.append('PipeWire.End(response);')
        if ret!='void': client.append('return result;')
        client.extend(['}','}']);server.extend(['break;','}'])
        dispatch.extend(server)
        return '\n'.join(client)
    for ret,name,args,setter in entries:
        if args is None:
            proxy.append('public '+ret+' '+name+' { get { '+method(ret,name,[],'target.'+name)+' }')
            if setter: proxy.append('set { '+method('void',name,[('',ret,'value')],'target.'+name+'=value')+' }')
            proxy.append('}')
            value='42' if name=='Cards' else 'default('+ret+')'
            test.append('public '+ret+' '+name+' { get { return '+value+'; }'+(' set {}' if setter else '')+' }')
            continue
        decl=', '.join(' '.join(filter(None,(mode,t,n))) for mode,t,n in args)
        actual=', '.join(' '.join(filter(None,(mode,n))) for mode,t,n in args)
        proxy.append('public '+ret+' '+name+'('+decl+') { '+method(ret,name,args,'target.'+name+'('+actual+')')+' }')
        lines=[n+'=default('+t+');' for mode,t,n in args if mode=='out']
        if name=='GetDatabaseConnectionString': lines.extend(['connectionString="test-db";','provider="SQLite";'])
        if name=='CurrentDbChannel': lines.extend(['user.CardId=7;','return 123;'])
        elif name=='Scan' and ret=='IChannel[]': lines.append('return new IChannel[]{channel};')
        elif name=='EnterCiMenu': lines.extend(['var h=OnCiMenu;if(h!=null)h(new CiMenu("test","sub","bottom",CiMenuState.Opened));','return true;'])
        elif ret!='void': lines.append('return default('+ret+');')
        test.append('public '+ret+' '+name+'('+decl+') { '+' '.join(lines)+' }')
    proxy.extend(dispatch+['default: throw new InvalidDataException("Unknown TV controller operation.");','} }','} }'])
    test.append('} }')
    output.write_text('\n'.join(proxy),encoding='utf-8')
    fake.write_text('\n'.join(test),encoding='utf-8')
    print('Generated',op,'typed controller operations',flush=True)
