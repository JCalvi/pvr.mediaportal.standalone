"""Build the MP2 Core3 3.0.24 business layer from pinned GPL source."""
import subprocess
import re
from xml.etree import ElementTree as ET

REVISION = '2d5f4c979d00eb3de978ef3a6de4055420b391df'
BASE = 'TvEngine3/TVLibrary/TVDatabase/TvBusinessLayer/'

def read_upstream(repo, path):
    return subprocess.check_output(['git', '-C', str(repo), 'show', REVISION + ':' + path]).decode('utf-8-sig').replace('\r\n', '\n')

# Exact source patches. Keep shared SQLite IDbConnection/IDbCommand logic.
EDITS = [
  [
    "using MySql.Data.MySqlClient;\n",
    ""
  ],
  [
    "      filesNotFound += FileNotExistsString(\"Gentle.Provider.MySQL.dll\");\n",
    ""
  ],
  [
    "      filesNotFound += FileNotExistsString(\"Gentle.Provider.SQLServer.dll\");\n",
    ""
  ],
  [
    "    //private void ImportMySqlThread(object aImportParam)\n    //{\n    //  lock (SingleInsert)\n    //  {\n    //    ImportParams MyParams = (ImportParams)aImportParam;\n    //    InsertMySql(MyParams);\n    //    _lastProgramUpdate = DateTime.Now;\n    //    StartResetProgramStatesThread(ThreadPriority.BelowNormal);\n    //  }\n    //}\n\n    //private void ImportSqlServerThread(object aImportParam)\n    //{\n    //  lock (SingleInsert)\n    //  {\n    //    ImportParams MyParams = (ImportParams)aImportParam;\n    //    InsertSqlServer(MyParams);\n    //    _lastProgramUpdate = DateTime.Now;\n    //    StartResetProgramStatesThread(ThreadPriority.BelowNormal);\n    //  }\n    //}\n\n",
    ""
  ],
  [
    "          case \"sqlite\":\n          case \"mysql\":\n            insertProgams = InsertProgramsMySql;\n            break;\n          case \"sqlserver\":\n            insertProgams = InsertProgramsSqlServer;\n            break;",
    "          case \"sqlite\":\n            insertProgams = InsertProgramsSqlite;\n            break;"
  ],
  [
    "    /// <summary>\n    /// Checks a MySQL table for corruption and optimizes / compacts it. Use this after lots of insert / delete operations.\n    /// </summary>\n    /// <param name=\"aTable\">The table which should be optimized. During the check process it will be locked.</param>\n    public void OptimizeMySql(string aTable)\n    {\n      Stopwatch benchClock = new Stopwatch();\n      benchClock.Start();\n      MySqlTransaction transact = null;\n      try\n      {\n        string connectString = (ProviderFactory.GetDefaultProvider()).ConnectionString;\n        if (string.IsNullOrEmpty(connectString))\n        {\n          return;\n        }\n\n        using (MySqlConnection connection = new MySqlConnection(connectString))\n        {\n          connection.Open();\n          transact = connection.BeginTransaction();\n          using (MySqlCommand cmd = new MySqlCommand(string.Format(\"LOCK TABLES {0} READ;\", aTable), connection))\n          {\n            cmd.ExecuteNonQuery();\n          }\n\n          using (MySqlCommand cmd = new MySqlCommand(string.Format(\"CHECK TABLE {0}\", aTable), connection))\n          {\n            cmd.ExecuteNonQuery();\n          }\n\n          using (MySqlCommand cmd = new MySqlCommand(string.Format(\"UNLOCK TABLES\"), connection))\n          {\n            cmd.ExecuteNonQuery();\n          }\n\n          using (MySqlCommand cmd = new MySqlCommand(string.Format(\"OPTIMIZE TABLE {0}\", aTable), connection))\n          {\n            cmd.ExecuteNonQuery();\n          }\n\n          transact.Commit();\n          benchClock.Stop();\n          Log.Info(\"BusinessLayer: OptimizeMySql successful - duration: {0}ms\",\n                   benchClock.ElapsedMilliseconds.ToString());\n        }\n      }\n      catch (Exception ex)\n      {\n        try\n        {\n          if (transact != null)\n          {\n            transact.Rollback();\n          }\n        }\n        catch (Exception ex2)\n        {\n          Log.Info(\"BusinessLayer: OptimizeMySql unsuccessful - ROLLBACK - {0}, {1}\", ex2.Message, ex2.StackTrace);\n        }\n        Log.Info(\"BusinessLayer: OptimizeMySql unsuccessful - {0}, {1}\", ex.Message, ex.StackTrace);\n      }\n    }\n\n",
    "    // Retain legacy public signature for binary compatibility only.\n    [Obsolete(\"The standalone engine supports SQLite only.\")]\n    public void OptimizeMySql(string aTable)\n    {\n      throw new NotSupportedException(\"MySQL is not supported by the standalone engine.\");\n    }\n\n"
  ],
  [
    "    private static void InsertProgramsSqlServer(ImportParams aImportParam)\n    {\n      SqlTransaction transact = null;\n      try\n      {\n        using (SqlConnection connection = new SqlConnection(aImportParam.ConnectString))\n        {\n          DeleteProgramsDelegate deletePrograms = null;\n\n          switch (aImportParam.ProgamsToDelete)\n          {\n            case DeleteBeforeImportOption.OverlappingPrograms:\n              IEnumerable<ProgramListPartition> partitions = aImportParam.ProgramList.GetPartitions();\n              deletePrograms =\n                () => ExecuteDeleteProgramsSqlServerCommand(partitions, connection, transact, aImportParam.SleepTime);\n              break;\n            case DeleteBeforeImportOption.ProgramsOnSameChannel:\n              IEnumerable<int> channelIds = aImportParam.ProgramList.GetChannelIds();\n              deletePrograms =\n                () => ExecuteDeleteProgramsSqlServerCommand(channelIds, connection, transact, aImportParam.SleepTime);\n              break;\n          }\n          connection.Open();\n          transact = connection.BeginTransaction();\n          if (deletePrograms != null)\n          {\n            deletePrograms();\n          }\n          ExecuteInsertProgramsSqlServerCommand(aImportParam.ProgramList, connection, transact, aImportParam.SleepTime);\n          transact.Commit();\n        }\n      }\n      catch (Exception ex)\n      {\n        try\n        {\n          if (transact != null)\n          {\n            transact.Rollback();\n          }\n        }\n        catch (Exception ex2)\n        {\n          Log.Info(\"BusinessLayer: InsertSqlServer unsuccessful - ROLLBACK - {0}, {1}\", ex2.Message, ex2.StackTrace);\n        }\n        Log.Info(\"BusinessLayer: InsertSqlServer caused an Exception - {0}, {1}\", ex.Message, ex.StackTrace);\n      }\n    }\n\n",
    ""
  ],
  [
    "        catch (MySqlException myex)\n        {\n          string errorRow = pIdChannel.Value + \", \" + pTitle.Value + \" : \" + pStartTime.Value + \"-\" + pEndTime.Value;\n          switch (myex.Number)\n          {\n            case 1062:\n              Log.Info(\"BusinessLayer: Your importer tried to add a duplicate entry: {0}\", errorRow);\n              break;\n            case 1406:\n              Log.Info(\"BusinessLayer: Your importer tried to add a too much info: {0}, {1}\", errorRow, myex.Message);\n              break;\n            default:\n              Log.Info(\"BusinessLayer: ExecuteInsertProgramsMySqlCommand caused a MySqlException - {0}, {1} {2}\",\n                       myex.Message,\n                       myex.Number, myex.HelpLink);\n              break;\n          }\n        }\n",
    ""
  ],
  [
    "    private static void ExecuteDeleteProgramsSqlServerCommand(IEnumerable<ProgramListPartition> deleteProgramRanges,\n                                                              SqlConnection aConnection,\n                                                              SqlTransaction aTransaction, int aDelay)\n    {\n      int aCounter = 0;\n      SqlCommand sqlCmd = new SqlCommand();\n\n      sqlCmd.CommandText =\n        \"DELETE FROM Program WHERE idChannel = @idChannel AND ((endTime > @rangeStart AND startTime < @rangeEnd) OR (startTime = endTime AND startTime BETWEEN @rangeStart AND @rangeEnd))\";\n\n      sqlCmd.Parameters.Add(\"idChannel\", SqlDbType.Int);\n      sqlCmd.Parameters.Add(\"rangeStart\", SqlDbType.DateTime);\n      sqlCmd.Parameters.Add(\"rangeEnd\", SqlDbType.DateTime);\n\n      try\n      {\n        sqlCmd.Connection = aConnection;\n        sqlCmd.Transaction = aTransaction;\n        // Prepare the command since we will reuse it quite often\n        // sqlCmd.Prepare(); <-- this would need exact param field length definitions\n      }\n      catch (Exception ex)\n      {\n        Log.Info(\"BusinessLayer: ExecuteDeleteProgramsSqlServerCommand - Prepare caused an Exception - {0}\", ex.Message);\n      }\n      foreach (ProgramListPartition partition in deleteProgramRanges)\n      {\n        sqlCmd.Parameters[\"idChannel\"].Value = partition.IdChannel;\n        sqlCmd.Parameters[\"rangeStart\"].Value = partition.Start;\n        sqlCmd.Parameters[\"rangeEnd\"].Value = partition.End;\n\n        try\n        {\n          // Finally insert all our data\n          sqlCmd.ExecuteNonQuery();\n          aCounter++;\n          // Avoid I/O starving\n          if (aCounter % 2 == 0)\n          {\n            Thread.Sleep(aDelay);\n          }\n        }\n        catch (Exception ex)\n        {\n          Log.Error(\"BusinessLayer: ExecuteDeleteProgramsSqlServerCommand error - {0}, {1}\", ex.Message, ex.StackTrace);\n        }\n      }\n      return;\n    }\n\n    private static void ExecuteDeleteProgramsSqlServerCommand(IEnumerable<int> channelIds, SqlConnection aConnection,\n                                                              SqlTransaction aTransaction, int aDelay)\n    {\n      int aCounter = 0;\n      SqlCommand sqlCmd = new SqlCommand();\n\n      sqlCmd.CommandText =\n        \"DELETE FROM Program WHERE idChannel = @idChannel\";\n\n      sqlCmd.Parameters.Add(\"idChannel\", SqlDbType.Int);\n\n      try\n      {\n        sqlCmd.Connection = aConnection;\n        sqlCmd.Transaction = aTransaction;\n        // Prepare the command since we will reuse it quite often\n        // sqlCmd.Prepare(); <-- this would need exact param field length definitions\n      }\n      catch (Exception ex)\n      {\n        Log.Info(\"BusinessLayer: ExecuteDeleteProgramsSqlServerCommand - Prepare caused an Exception - {0}\", ex.Message);\n      }\n      foreach (int idChannel in channelIds)\n      {\n        sqlCmd.Parameters[\"idChannel\"].Value = idChannel;\n\n        try\n        {\n          // Finally insert all our data\n          sqlCmd.ExecuteNonQuery();\n          aCounter++;\n          // Avoid I/O starving\n          if (aCounter % 2 == 0)\n          {\n            Thread.Sleep(aDelay);\n          }\n        }\n        catch (Exception ex)\n        {\n          Log.Error(\"BusinessLayer: ExecuteDeleteProgramsSqlServerCommand error - {0}, {1}\", ex.Message, ex.StackTrace);\n        }\n      }\n      return;\n    }\n\n    private static void ExecuteInsertProgramsSqlServerCommand(IEnumerable<Program> aProgramList,\n                                                              SqlConnection aConnection,\n                                                              SqlTransaction aTransaction, int aDelay)\n    {\n      int aCounter = 0;\n      SqlCommand sqlCmd = new SqlCommand();\n      List<Program> currentInserts = new List<Program>(aProgramList);\n\n      sqlCmd.CommandText =\n        \"INSERT INTO Program (idChannel, startTime, endTime, title, description, seriesNum, episodeNum, genre, originalAirDate, classification, starRating, state, parentalRating, episodeName, episodePart) VALUES (@idChannel, @startTime, @endTime, @title, @description, @seriesNum, @episodeNum, @genre, @originalAirDate, @classification, @starRating, @state, @parentalRating, @episodeName, @episodePart)\";\n\n      sqlCmd.Parameters.Add(\"idChannel\", SqlDbType.Int);\n      sqlCmd.Parameters.Add(\"startTime\", SqlDbType.DateTime);\n      sqlCmd.Parameters.Add(\"endTime\", SqlDbType.DateTime);\n      sqlCmd.Parameters.Add(\"title\", SqlDbType.VarChar);\n      sqlCmd.Parameters.Add(\"description\", SqlDbType.VarChar);\n      sqlCmd.Parameters.Add(\"seriesNum\", SqlDbType.VarChar);\n      sqlCmd.Parameters.Add(\"episodeNum\", SqlDbType.VarChar);\n      sqlCmd.Parameters.Add(\"genre\", SqlDbType.VarChar);\n      sqlCmd.Parameters.Add(\"originalAirDate\", SqlDbType.DateTime);\n      sqlCmd.Parameters.Add(\"classification\", SqlDbType.VarChar);\n      sqlCmd.Parameters.Add(\"starRating\", SqlDbType.Int);\n      sqlCmd.Parameters.Add(\"state\", SqlDbType.Int);\n      sqlCmd.Parameters.Add(\"parentalRating\", SqlDbType.Int);\n      sqlCmd.Parameters.Add(\"episodeName\", SqlDbType.VarChar);\n      sqlCmd.Parameters.Add(\"episodePart\", SqlDbType.VarChar);\n\n      try\n      {\n        sqlCmd.Connection = aConnection;\n        sqlCmd.Transaction = aTransaction;\n        // Prepare the command since we will reuse it quite often\n        // sqlCmd.Prepare(); <-- this would need exact param field length definitions\n      }\n      catch (Exception ex)\n      {\n        Log.Info(\"BusinessLayer: ExecuteInsertProgramsSqlServerCommand - Prepare caused an Exception - {0}\", ex.Message);\n      }\n      foreach (Program prog in currentInserts)\n      {\n        sqlCmd.Parameters[\"idChannel\"].Value = prog.IdChannel;\n        sqlCmd.Parameters[\"startTime\"].Value = prog.StartTime;\n        sqlCmd.Parameters[\"endTime\"].Value = prog.EndTime;\n        sqlCmd.Parameters[\"title\"].Value = prog.Title;\n        sqlCmd.Parameters[\"description\"].Value = prog.Description;\n        sqlCmd.Parameters[\"seriesNum\"].Value = prog.SeriesNum;\n        sqlCmd.Parameters[\"episodeNum\"].Value = prog.EpisodeNum;\n        sqlCmd.Parameters[\"genre\"].Value = prog.Genre;\n        sqlCmd.Parameters[\"originalAirDate\"].Value = prog.OriginalAirDate;\n        sqlCmd.Parameters[\"classification\"].Value = prog.Classification;\n        sqlCmd.Parameters[\"starRating\"].Value = prog.StarRating;\n        sqlCmd.Parameters[\"state\"].Value = 0; // prog.Notify;\n        sqlCmd.Parameters[\"parentalRating\"].Value = prog.ParentalRating;\n        sqlCmd.Parameters[\"episodeName\"].Value = prog.EpisodeName;\n        sqlCmd.Parameters[\"episodePart\"].Value = prog.EpisodePart;\n\n        try\n        {\n          // Finally insert all our data\n          sqlCmd.ExecuteNonQuery();\n          aCounter++;\n          // Avoid I/O starving\n          if (aCounter % 2 == 0)\n          {\n            Thread.Sleep(aDelay);\n          }\n        }\n        catch (SqlException msex)\n        {\n          string errorRow = sqlCmd.Parameters[\"idChannel\"].Value + \", \" + sqlCmd.Parameters[\"title\"].Value + \" : \" +\n                            sqlCmd.Parameters[\"startTime\"].Value + \"-\" + sqlCmd.Parameters[\"endTime\"].Value;\n          switch (msex.Number)\n          {\n            case 2601:\n              Log.Info(\"BusinessLayer: Your importer tried to add a duplicate entry: {0}\", errorRow);\n              break;\n            case 8152:\n              Log.Info(\"BusinessLayer: Your importer tried to add a too much info: {0}, {1}\", errorRow, msex.Message);\n              break;\n            default:\n              Log.Info(\"BusinessLayer: ExecuteInsertProgramsSqlServerCommand caused a SqlException - {0}, {1} {2}\",\n                       msex.Message, msex.Number,\n                       msex.HelpLink);\n              break;\n          }\n        }\n        catch (Exception ex)\n        {\n          Log.Error(\"BusinessLayer: ExecuteInsertProgramsSqlServerCommand error - {0}, {1}\", ex.Message, ex.StackTrace);\n        }\n      }\n      return;\n    }\n\n",
    ""
  ],
  [
    "        //using (MySqlConnection connection = new MySqlConnection(aImportParam.ConnectString))\n",
    ""
  ]
]
RENAMES = [
  [
    "ExecuteDeleteProgramsMySqlCommand",
    "ExecuteDeleteProgramsSqliteCommand"
  ],
  [
    "ExecuteInsertProgramsMySqlCommand",
    "ExecuteInsertProgramsSqliteCommand"
  ],
  [
    "InsertProgramsMySql",
    "InsertProgramsSqlite"
  ],
  [
    "InsertMySQL/InsertMSSQL",
    "SQLite import"
  ],
  [
    "InsertSqlServer unsuccessful",
    "SQLite import unsuccessful"
  ],
  [
    "InsertMySql caused",
    "SQLite import caused"
  ],
  [
    "provider == \"mysql\" || provider == \"sqlite\"",
    "provider == \"sqlite\""
  ],
  [
    "aProvider == \"mysql\" || aProvider == \"sqlite\"",
    "aProvider == \"sqlite\""
  ]
]

def patch_business(text):
    for old, replacement in EDITS:
        if text.count(old) != 1:
            raise ValueError('Unexpected business layer: ' + old[:100])
        text = text.replace(old, replacement)
    for old, replacement in RENAMES:
        if old not in text:
            raise ValueError('Missing business layer token: ' + old)
        text = text.replace(old, replacement)
    if re.search(r'MySql(?:Connection|Command|Transaction|Exception|DataAdapter|DbType)|using MySql\.|InsertProgramsSqlServer|Execute(?:Delete|Insert)ProgramsSqlServerCommand', text):
        raise ValueError('External database provider code remains')
    for token in ('case "sqlite":', 'InsertProgramsSqlite', 'IDbTransaction', 'AddParameter', 'Prepare(sqlCmd)', 'ExecuteDeleteProgramsSqliteCommand', 'ExecuteInsertProgramsSqliteCommand'):
        if token not in text:
            raise ValueError('Missing SQLite import path: ' + token)
    return text

def build_business(repo, work, compile_cs):
    work.mkdir()
    project = ET.fromstring(read_upstream(repo, BASE + 'TvBusinessLayer.csproj'))
    sources = []
    for item in project.findall('.//{*}Compile'):
        rel = item.attrib['Include'].replace(chr(92), '/')
        path = 'Common-MP-TVE3/SolutionInfo.cs' if rel.startswith('../') else BASE + rel
        text = read_upstream(repo, path)
        if rel == 'BusinessLayer.cs':
            text = patch_business(text)
        dest = work / ('SolutionInfo.cs' if rel.startswith('../') else rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding='utf-8-sig')
        sources.append(dest)
    compile_cs('TvBusinessLayer.dll', sources,
               'Gentle.Common.dll Gentle.Framework.dll DirectShowLib.dll TvLibrary.Interfaces.dll TVDatabase.dll',
               'System.Data System.Xml')
