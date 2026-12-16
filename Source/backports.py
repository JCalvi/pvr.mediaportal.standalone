"""Selected upstream TVE3 changes that do not require a database upgrade."""
import subprocess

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
    from prepare_resources import generate_resources
    src=repo/'TvEngine3/TVLibrary/Plugins/XmlTvImport'
    resources=generate_resources(src/'XmlTvImport.csproj',out)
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
                  }''', '''                  using (var input = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.Read))
                  using (var zip = new ZipArchive(input, ZipArchiveMode.Read))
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
                      using (var source = entry.Open())
                      using (var output = File.Open(destination, FileMode.Create, FileAccess.Write, FileShare.None))
                        source.CopyTo(output);
                      File.SetLastWriteTime(destination, entry.LastWriteTime.DateTime);
                      if (firstFile == null) firstFile = destination;
                    }
                    if (RenameFileInZIp && firstFile != null)
                    {
                      sourceFileName = firstFile;
                      destinationFileName = Path.Combine(root, "tvguide.xml");
                    }
                  }''')
    # PowerScheduler is not shipped. Keep XMLTV's own timer, importer,
    # remote guide download and actual power-event handler intact.
    patch('using TvEngine.PowerScheduler.Interfaces;', '')
    patch('''        if (GlobalServiceProvider.Instance.IsRegistered<IPowerScheduler>() &&
            GlobalServiceProvider.Instance.Get<IPowerScheduler>().IsSuspendInProgress())
        {
          return;
        }''','')
    import re
    importer=re.sub(r'(?m)^[ \t]*SetStandbyAllowed\((?:true|false)\);[ \t]*\n','',importer)
    a=importer.index('    private void EPGScheduleDue()')
    b=importer.index('    #endregion',a)
    importer=importer[:a]+importer[b:]
    patch('      RegisterForEPGSchedule();','')
    if re.search(r'\b(?:IPowerScheduler|IEpgHandler|EPGScheduleHandler|SetStandbyAllowed|RegisterForEPGSchedule)\b',importer):
        raise ValueError('Remaining XMLTV PowerScheduler dependency')
    target.write_text(importer,encoding='utf-8-sig')
    return [out/'SolutionInfo.cs',target]+sorted(p for p in src.rglob('*.cs') if p.name!=target.name and 'obj' not in p.parts),resources
