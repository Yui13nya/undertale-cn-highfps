// Undertale CN High-FPS Builder - Licensed under GNU GPL v3.0 or later.
// Optional accessibility/practice helper: press R (default VK 82) during battle to restore full HP,
// clear Sans KR (global.km), and restore Photoshop Flowey battle HP (global.my_hp -> 50).
using System;
using UndertaleModLib.Models;
using UndertaleModLib.Compiler;

EnsureDataLoaded();

var first = Data.GameObjects.ByName("obj___fl_first");
if (first == null)
    throw new Exception("obj___fl_first not found; build UndertaleEssentials first.");

int vk = 82; // R key (zero conflicts across all 1,709 game objects)
string vkEnv = Environment.GetEnvironmentVariable("HEAL_VK");
if (!string.IsNullOrEmpty(vkEnv))
    vk = int.Parse(vkEnv);

string codeName = $"gml_Object_obj___fl_first_KeyPress_{vk}";
const string gml = @"if (global.__fl_menu == 0)
{
    if (instance_exists(obj_battlecontroller))
    {
        if (global.hp > 0)
        {
            var healed = 0;
            if (global.hp < global.maxhp)
            {
                global.hp = global.maxhp;
                healed = 1;
            }
            if (variable_global_exists(""km""))
            {
                if (global.km > 0)
                {
                    global.km = 0;
                    healed = 1;
                }
            }
            if (healed)
                audio_play_sound(snd_heal_c, 90, false);
        }
    }
    else if (instance_exists(obj_vsflowey_heart))
    {
        if (global.my_hp > 0 && global.my_hp < 50)
        {
            global.my_hp = 50;
            audio_play_sound(snd_heal_c, 90, false);
        }
    }
}
";

var group = new CodeImportGroup(Data);
group.QueueReplace(codeName, gml);
var res = group.Import(false);
if (!res.Successful)
{
    Console.WriteLine(res.PrintAllErrors(false));
    throw new Exception("compile battle heal hotkey failed");
}
Console.WriteLine($"Battle full-heal hotkey attached: {codeName} (VK={vk})");
