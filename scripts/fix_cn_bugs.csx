// Undertale CN High-FPS Builder - Licensed under GNU GPL v3.0 or later.
// Fixes two classes of bugs affecting Chinese patches (safe no-op on vanilla English):
//   1. Compares textdata_en against untouched official textdata_ja and repairs unique entries
//      whose official '/*' (stay-alive dual-writer terminator) was mistakenly translated as '/%%'
//      (fixes 13 fatal crashes in Bratty & Catty's shop obj_shop3 + True Pacifist Lost Souls
//      softlock obj_ripoff_toriel_665).
//   2. Adds instance_exists(brattywriter) / instance_exists(cattywriter) guards in obj_shop3_Draw_0.
using System;
using System.Linq;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using UndertaleModLib.Models;
using UndertaleModLib.Decompiler;
using UndertaleModLib.Compiler;

EnsureDataLoaded();
var ctx = new GlobalDecompileContext(Data);

// 1. Auto-detect and fix broken '/*' -> '/%%' terminators on unique (non-shared) strings
var tdEn = Data.Code.ByName("gml_Script_textdata_en");
var tdJa = Data.Code.ByName("gml_Script_textdata_ja");
int fixedStrings = 0;

if (tdEn != null && tdJa != null)
{
    var enTxt = new Underanalyzer.Decompiler.DecompileContext(ctx, tdEn, Data.ToolInfo.DecompilerSettings).DecompileToString();
    var jaTxt = new Underanalyzer.Decompiler.DecompileContext(ctx, tdJa, Data.ToolInfo.DecompilerSettings).DecompileToString();

    var rx = new Regex(@"ds_map_add\(.*?, ""([^""]+)"", ""(.*)""\);");
    var enMap = new Dictionary<string, string>();
    var jaMap = new Dictionary<string, string>();
    var valToKeys = new Dictionary<string, List<string>>();

    foreach (var l in enTxt.Split('\n'))
    {
        var m = rx.Match(l);
        if (!m.Success) continue;
        var k = m.Groups[1].Value;
        var v = m.Groups[2].Value;
        enMap[k] = v;
        if (!valToKeys.ContainsKey(v)) valToKeys[v] = new List<string>();
        valToKeys[v].Add(k);
    }
    foreach (var l in jaTxt.Split('\n'))
    {
        var m = rx.Match(l);
        if (m.Success) jaMap[m.Groups[1].Value] = m.Groups[2].Value;
    }

    foreach (var kv in enMap)
    {
        if (!jaMap.TryGetValue(kv.Key, out var jv)) continue;
        if (jv.TrimEnd().EndsWith("/*") && kv.Value.TrimEnd().EndsWith("/%%"))
        {
            // Skip strings shared across multiple unrelated text keys (e.g. obj_shop1_265)
            if (valToKeys[kv.Value].Count != 1)
            {
                Console.WriteLine($"SKIP shared key {kv.Key} (shared with {string.Join(", ", valToKeys[kv.Value])})");
                continue;
            }
            var matches = Data.Strings.Where(s => s.Content == kv.Value).ToList();
            if (matches.Count != 1) continue;

            int cut = kv.Value.LastIndexOf("/%%", StringComparison.Ordinal);
            matches[0].Content = kv.Value.Substring(0, cut) + "/*" + kv.Value.Substring(cut + 3);
            fixedStrings++;
            Console.WriteLine($"Fixed terminator {kv.Key}: /%% -> /*");
        }
    }
}
Console.WriteLine($"Total broken terminators fixed: {fixedStrings}");

// 2. Guard unchecked brattywriter/cattywriter accesses in obj_shop3_Draw_0
var shop3Code = Data.Code.ByName("gml_Object_obj_shop3_Draw_0");
if (shop3Code != null)
{
    var gml = new Underanalyzer.Decompiler.DecompileContext(ctx, shop3Code, Data.ToolInfo.DecompilerSettings).DecompileToString();
    var replacements = new (string oldS, string newS)[] {
        ("if (con == 4 && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))",
         "if (con == 4 && instance_exists(brattywriter) && instance_exists(cattywriter) && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))"),
        ("if (brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))",
         "if (instance_exists(brattywriter) && instance_exists(cattywriter) && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))"),
        ("if (cattywriter.stringno == 1)",
         "if (instance_exists(cattywriter) && cattywriter.stringno == 1)"),
        ("if (con == 200 && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))",
         "if (con == 200 && instance_exists(brattywriter) && instance_exists(cattywriter) && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))"),
        ("if (con == 900 && brattywriter.halt != 0 && cattywriter.halt == 6 && control_check_pressed(0))",
         "if (con == 900 && instance_exists(brattywriter) && instance_exists(cattywriter) && brattywriter.halt != 0 && cattywriter.halt == 6 && control_check_pressed(0))"),
        ("if ((con == 998 || con == 999) && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))",
         "if ((con == 998 || con == 999) && instance_exists(brattywriter) && instance_exists(cattywriter) && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))"),
        ("if (selling == 1 && sell == 2 && instance_exists(OBJ_WRITER) && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))",
         "if (selling == 1 && sell == 2 && instance_exists(OBJ_WRITER) && instance_exists(brattywriter) && instance_exists(cattywriter) && brattywriter.halt != 0 && cattywriter.halt != 0 && control_check_pressed(0))")
    };

    int guardCount = 0;
    foreach (var (oldS, newS) in replacements)
    {
        if (gml.Contains(oldS))
        {
            gml = gml.Replace(oldS, newS);
            guardCount++;
        }
    }
    if (guardCount > 0)
    {
        var group = new CodeImportGroup(Data);
        group.QueueReplace("gml_Object_obj_shop3_Draw_0", gml);
        var res = group.Import(false);
        if (!res.Successful)
        {
            Console.WriteLine(res.PrintAllErrors(false));
            throw new Exception("compile obj_shop3_Draw_0 failed");
        }
        Console.WriteLine($"Guarded {guardCount}/{replacements.Length} patterns in gml_Object_obj_shop3_Draw_0");
    }
}
Console.WriteLine("fix_cn_bugs ok");
