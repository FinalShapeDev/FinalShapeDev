using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Collections.Generic;

// Compare two directory snapshots by relative path and file content.
class Program
{
    static Dictionary<string, string> Snapshot(string root)
    {
        root = Path.GetFullPath(root).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        var files = new Dictionary<string, string>(StringComparer.Ordinal);
        var pending = new Stack<string>();
        pending.Push(root);
        using (var sha = SHA256.Create())
        {
            while (pending.Count > 0)
            {
                foreach (var path in Directory.EnumerateFileSystemEntries(pending.Pop()))
                {
                    var flags = File.GetAttributes(path);
                    if ((flags & FileAttributes.ReparsePoint) != 0) continue;
                    if ((flags & FileAttributes.Directory) != 0) pending.Push(path);
                    else using (var stream = File.OpenRead(path))
                        files.Add(path.Substring(root.Length), BitConverter.ToString(sha.ComputeHash(stream)));
                }
            }
        }
        return files;
    }

    static int Main(string[] args)
    {
        if (args.Length != 2) { Console.Error.WriteLine("Usage: manifest BEFORE AFTER"); return 2; }
        try
        {
            var before = Snapshot(args[0]);
            var after = Snapshot(args[1]);
            bool changed = false;
            foreach (var path in before.Keys.Union(after.Keys).OrderBy(p => p, StringComparer.Ordinal))
            {
                string oldHash, newHash;
                before.TryGetValue(path, out oldHash);
                after.TryGetValue(path, out newHash);
                if (oldHash == newHash) continue;
                string status = oldHash == null ? "added" : newHash == null ? "removed" : "modified";
                Console.WriteLine("{0}\t{1}", status, path);
                changed = true;
            }
            return changed ? 1 : 0;
        }
        catch (Exception error) { Console.Error.WriteLine(error.Message); return 2; }
    }
}
