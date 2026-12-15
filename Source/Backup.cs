using System;
using System.Data.SQLite;
using System.IO;
namespace KodiTV
{
    internal static class Backup
    {
        internal static void ForSetup(SQLiteConnection db) { Save(db,"BeforeSetup"); }
        internal static void ForUpdate(SQLiteConnection db) { Save(db,"BeforeUpdate"); }
        static void Save(SQLiteConnection db,string prefix)
        {
            string dir = Directory.CreateDirectory(Path.Combine(Paths.Root, "Backups")).FullName;
            string path = Path.Combine(dir, prefix+"-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fffffff") + ".s3db");
            var options = new SQLiteConnectionStringBuilder { DataSource = path, Pooling = false };
            using (var copy = new SQLiteConnection(options.ConnectionString))
            {
                copy.Open();
                db.BackupDatabase(copy, "main", "main", -1, null, 0);
                using (var test = copy.CreateCommand())
                {
                    test.CommandText = "PRAGMA integrity_check";
                    if (Convert.ToString(test.ExecuteScalar()) != "ok") throw new IOException("Database backup failed integrity check.");
                }
            }
            FileLog.Write("Backup",prefix+" backup: " + path,null);
            var backups = Directory.GetFiles(dir, prefix+"-*.s3db");
            Array.Sort(backups, StringComparer.Ordinal);
            for (int i=0; i<backups.Length-5; ++i)
                if (System.Text.RegularExpressions.Regex.IsMatch(Path.GetFileName(backups[i]), "^"+prefix+@"-[0-9]{8}-[0-9]{6}-[0-9]{7}\.s3db$"))
                    File.Delete(backups[i]);
        }

    }
}
