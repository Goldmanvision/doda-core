// DODA_UI_ACTIONS_V1
// UI-only semantic input definitions. No binding mutation or gameplay state.
class DoDAUIInputActions : Object
{
    const NONE = 0;
    const TOGGLE = 1;
    const PRIMARY = 2;
    const BACK = 3;
    const CLEAR = 4;
    const PREVIOUS = 5;
    const NEXT = 6;
    const PAGE_PREVIOUS = 7;
    const PAGE_NEXT = 8;
    const FIRST = 9;
    const LAST = 10;
    const CATEGORY_NEXT = 11;

    static ui String CommandName(int actionId)
    {
        switch (actionId)
        {
        case TOGGLE: return "doda_ui_toggle";
        case PRIMARY: return "doda_ui_action1";
        case BACK: return "doda_ui_action2";
        case CLEAR: return "doda_ui_clear";
        case PREVIOUS: return "doda_ui_previous";
        case NEXT: return "doda_ui_next";
        case PAGE_PREVIOUS: return "doda_ui_page_previous";
        case PAGE_NEXT: return "doda_ui_page_next";
        case FIRST: return "doda_ui_first";
        case LAST: return "doda_ui_last";
        case CATEGORY_NEXT: return "doda_ui_category_next";
        default: return "";
        }
    }

    static ui int ResolveKey(int key)
    {
        // Searching known bindings avoids indexing native Bindings with an
        // unchecked raw input value. Exact direct-command bindings only.
        Array<int> keys;
        for (int actionId = TOGGLE; actionId <= CATEGORY_NEXT; actionId++)
        {
            keys.Clear();
            Bindings.GetAllKeysForCommand(keys, CommandName(actionId));
            for (int i = 0; i < keys.Size(); i++)
            {
                if (keys[i] == key) return actionId;
            }
        }
        return NONE;
    }

    static ui String Label(int actionId)
    {
        Array<int> keys;
        Bindings.GetAllKeysForCommand(keys, CommandName(actionId));
        if (keys.Size() == 0) return "UNBOUND";
        // Compact HUD prompts show the first binding. Options lists all.
        return KeyBindings.NameKeys(keys[0], 0, false);
    }

    static ui void Trace(int actionId, int key, String phase,
        bool active, String disposition)
    {
        if (consoleplayer < 0 || consoleplayer >= MAXPLAYERS) return;
        let setting = CVar.GetCVar("doda_debug_ui_input", players[consoleplayer]);
        if (setting == null || !setting.GetBool()) return;

        Console.Printf(
            "[DoDA-UI-INPUT] key=%d action=%d command=%s phase=%s active=%d result=%s",
            key, actionId, CommandName(actionId), phase, int(active), disposition
        );
    }
}