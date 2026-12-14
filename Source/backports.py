"""Selected upstream TVE3 changes that do not require a database upgrade."""
import hashlib, subprocess
import dnfile

revision = 'd1f11e283bd918521b1613b3488fe417fa2e5157'

def upstream(repo, name):
    return subprocess.check_output(['git','-C',str(repo),'show',
        revision+':TvEngine3/TVLibrary/'+name]).decode('utf-8-sig').replace('\r\n','\n')

def service(repo, out):
    for name in ['CardManagement/CardAllocation/AdvancedCardAllocation.cs','Util.cs']:
        (out/name).write_text(upstream(repo,'TvService/'+name),encoding='utf-8-sig')
    # Keep the MP2 SQLite business assembly intact. Only the idle grabber uses this copy.
    epg=upstream(repo,'TVDatabase/TvBusinessLayer/EpgDBUpdater.cs')
    (out/'KodiEpg.cs').write_text(epg.replace('EpgHole','KodiEpgHole').replace('EpgDBUpdater','KodiEpgDBUpdater'),encoding='utf-8-sig')
    card=out/'Epg/EpgCard.cs'
    card.write_text(card.read_text(encoding='utf-8-sig').replace('EpgDBUpdater','KodiEpgDBUpdater'),encoding='utf-8-sig')

def xmltv(repo, mp2, out):
    binary=mp2/'Plugins/SlimTv.Service3/Plugins/XmlTvImport.dll'
    if hashlib.sha256(binary.read_bytes()).hexdigest()!='d5007bf5c11056846a587b5612247460ae9f9cf741e8b234276d98b14f827560':
        raise ValueError('Expected the MP2.5 XmlTvImport resource assembly')
    pe=dnfile.dnPE(str(binary))
    resources=[]
    for item in pe.net.mdtables.ManifestResource:
        name=str(item.Name)
        if not name.endswith('.resources'): continue
        pos=pe.net.struct.ResourcesRva+item.Offset
        size=int.from_bytes(pe.get_data(pos,4),'little')
        path=out/name
        path.write_bytes(pe.get_data(pos+4,size))
        resources.append('-resource:'+str(path)+','+name)
    src=repo/'TvEngine3/TVLibrary/Plugins/XmlTvImport'
    importer=upstream(repo,'Plugins/XmlTvImport/XmlTvImporter.cs')
    target=out/'XmlTvImporter.cs'
    importer=importer.replace('PathManager.GetDataPath','System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MPStandalone")')
    def patch(old, new):
        nonlocal importer
        if importer.count(old)!=1: raise ValueError('Unexpected XMLTV source: '+old)
        importer=importer.replace(old,new)
    patch('using Ionic.Zip;', 'using System.IO.Compression;')
    patch('''                  using (ZipFile zip = new ZipFile(path))
                  {
                    zip.ExtractAll(newLoc, true);
                    if (RenameFileInZIp == true)
                    {
                      sourceFileName = newLoc + (zip.EntryFileNames[0]);
                      destinationFileName = newLoc + "tvguide.xml";
                    }
                  }''', '''                  using (ZipArchive zip = ZipFile.OpenRead(path))
                  {
                    string root = Path.GetFullPath(newLoc).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar) + Path.DirectorySeparatorChar;
                    string firstFile = null;
                    foreach (ZipArchiveEntry entry in zip.Entries)
                    {
                      string destination = Path.GetFullPath(Path.Combine(root, entry.FullName));
                      if (!destination.StartsWith(root, StringComparison.OrdinalIgnoreCase) ||
                          entry.FullName.Contains(":"))
                        throw new IOException("XMLTV ZIP entry outside guide folder.");
                      if (String.IsNullOrEmpty(entry.Name))
                      {
                        Directory.CreateDirectory(destination);
                        continue;
                      }
                      Directory.CreateDirectory(Path.GetDirectoryName(destination));
                      entry.ExtractToFile(destination, true);
                      if (firstFile == null) firstFile = destination;
                    }
                    if (RenameFileInZIp && firstFile != null)
                    {
                      sourceFileName = firstFile;
                      destinationFileName = Path.Combine(root, "tvguide.xml");
                    }
                  }''')
    target.write_text(importer,encoding='utf-8-sig')
    return [out/'SolutionInfo.cs',target]+sorted(p for p in src.rglob('*.cs') if p.name!=target.name and 'obj' not in p.parts),resources
