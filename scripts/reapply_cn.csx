// Undertale CN High-FPS Builder - Licensed under GNU GPL v3.0 or later.
// Re-applies extracted legacy Chinese strings and fonts into a clean UTMT-valid data.win,
// safely detaching any variable/function/asset identifiers that share string slots with dialogue
// (e.g., "hand" / "leg" in the 2019 Tieba Chinese patch).
using System;
using System.IO;
using System.Collections.Generic;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UndertaleModLib.Models;

EnsureDataLoaded();
string workDir = Environment.GetEnvironmentVariable("CN_WORK_DIR");
string stringsPath = Path.Combine(workDir, "cn_strings.json");
string fontsPath = Path.Combine(workDir, "cn_fonts.json");

var strDict = JsonConvert.DeserializeObject<Dictionary<string, string>>(File.ReadAllText(stringsPath));
var translatedSet = new HashSet<UndertaleString>();
foreach (var kv in strDict)
{
    int idx = int.Parse(kv.Key);
    translatedSet.Add(Data.Strings[idx]);
}

var detachedCache = new Dictionary<UndertaleString, UndertaleString>();
UndertaleString DetachIfNeeded(UndertaleString s)
{
    if (s == null || !translatedSet.Contains(s)) return s;
    if (!detachedCache.TryGetValue(s, out var fresh))
    {
        fresh = new UndertaleString(s.Content);
        Data.Strings.Add(fresh);
        detachedCache[s] = fresh;
        Console.WriteLine($"Detached identifier string: '{s.Content}' -> Strings[{Data.Strings.Count - 1}]");
    }
    return fresh;
}

foreach (var v in Data.Variables)
{
    var nv = DetachIfNeeded(v.Name);
    if (!ReferenceEquals(nv, v.Name))
    {
        v.Name = nv;
        v.NameStringID = Data.Strings.IndexOf(nv);
    }
}
foreach (var fn in Data.Functions)
{
    var nf = DetachIfNeeded(fn.Name);
    if (!ReferenceEquals(nf, fn.Name))
    {
        fn.Name = nf;
        fn.NameStringID = Data.Strings.IndexOf(nf);
    }
}
foreach (var o in Data.GameObjects) o.Name = DetachIfNeeded(o.Name);
foreach (var r in Data.Rooms) r.Name = DetachIfNeeded(r.Name);
foreach (var sp in Data.Sprites) sp.Name = DetachIfNeeded(sp.Name);
foreach (var sc in Data.Scripts) sc.Name = DetachIfNeeded(sc.Name);
foreach (var sn in Data.Sounds) sn.Name = DetachIfNeeded(sn.Name);
foreach (var ft in Data.Fonts) ft.Name = DetachIfNeeded(ft.Name);
foreach (var bg in Data.Backgrounds) bg.Name = DetachIfNeeded(bg.Name);
foreach (var pt in Data.Paths) pt.Name = DetachIfNeeded(pt.Name);

int strCount = 0;
foreach (var kv in strDict)
{
    int idx = int.Parse(kv.Key);
    Data.Strings[idx].Content = kv.Value;
    strCount++;
}
Console.WriteLine($"Re-applied {strCount} Chinese strings (total Strings={Data.Strings.Count}).");

var fontsArr = JArray.Parse(File.ReadAllText(fontsPath));
foreach (JObject fo in fontsArr)
{
    int idx = (int)fo["index"];
    int txtrIdx = (int)fo["txtr_index"];
    var tp = (JArray)fo["tpag"];

    var tpag = new UndertaleTexturePageItem
    {
        SourceX = (ushort)(int)tp[0],
        SourceY = (ushort)(int)tp[1],
        SourceWidth = (ushort)(int)tp[2],
        SourceHeight = (ushort)(int)tp[3],
        TargetX = (ushort)(int)tp[4],
        TargetY = (ushort)(int)tp[5],
        TargetWidth = (ushort)(int)tp[6],
        TargetHeight = (ushort)(int)tp[7],
        BoundingWidth = (ushort)(int)tp[8],
        BoundingHeight = (ushort)(int)tp[9],
        TexturePage = Data.EmbeddedTextures[txtrIdx]
    };
    Data.TexturePageItems.Add(tpag);

    var font = Data.Fonts[idx];
    font.EmSize = (float)fo["em"];
    font.Bold = (bool)fo["bold"];
    font.Italic = (bool)fo["italic"];
    font.RangeStart = (ushort)(int)fo["rstart"];
    font.Charset = (byte)(int)fo["chset"];
    font.AntiAliasing = (byte)(int)fo["aa"];
    font.RangeEnd = (uint)(long)fo["rend"];
    font.ScaleX = (float)fo["sx"];
    font.ScaleY = (float)fo["sy"];
    font.Texture = tpag;

    font.Glyphs.Clear();
    foreach (JArray g in (JArray)fo["glyphs"])
    {
        var glyph = new UndertaleFont.Glyph
        {
            Character = (ushort)(int)g[0],
            SourceX = (ushort)(int)g[1],
            SourceY = (ushort)(int)g[2],
            SourceWidth = (ushort)(int)g[3],
            SourceHeight = (ushort)(int)g[4],
            Shift = (short)(int)g[5],
            Offset = (short)(int)g[6]
        };
        foreach (JArray k in (JArray)g[7])
        {
            glyph.Kerning.Add(new UndertaleFont.Glyph.GlyphKerning
            {
                Character = (short)(int)k[0],
                ShiftModifier = (short)(int)k[1]
            });
        }
        font.Glyphs.Add(glyph);
    }
    Console.WriteLine($"Re-applied font[{idx}] {font.Name.Content}: {font.Glyphs.Count} glyphs -> TXTR[{txtrIdx}]");
}
Console.WriteLine("cn_reapply ok");
