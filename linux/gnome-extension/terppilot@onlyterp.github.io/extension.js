// TerpPilot for GNOME Shell. On Wayland no program can list, raise or move windows, press keys or hear a global shortcut: only the shell can.
// This does it for TerpPilot, over D-Bus: destination org.gnome.Shell, path /org/onlyterp/TerpPilot/Shell.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as Keyboard from 'resource:///org/gnome/shell/ui/status/keyboard.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
// ---- everything below is the same for all versions: old.py makes the folder for GNOME 42 to 44 from it

const VERSION = 1;
const PATH = '/org/onlyterp/TerpPilot/Shell';
const NAME = 'org.onlyterp.TerpPilot.Shell';
const IFACE = `<node><interface name="${NAME}">
  <method name="Hello"><arg type="s" direction="in" name="token"/><arg type="s" direction="out" name="about"/></method>
  <method name="List"><arg type="s" direction="out" name="windows"/></method>
  <method name="Activate"><arg type="t" direction="in" name="id"/></method>
  <method name="Act"><arg type="t" direction="in" name="id"/><arg type="s" direction="in" name="what"/><arg type="s" direction="out" name="place"/></method>
  <method name="Move"><arg type="t" direction="in" name="id"/><arg type="i" direction="in" name="x"/><arg type="i" direction="in" name="y"/><arg type="i" direction="in" name="w"/><arg type="i" direction="in" name="h"/></method>
  <method name="Screens"><arg type="s" direction="out" name="screens"/></method>
  <method name="Picture"><arg type="i" direction="in" name="x"/><arg type="i" direction="in" name="y"/><arg type="i" direction="in" name="w"/><arg type="i" direction="in" name="h"/><arg type="ay" direction="out" name="png"/></method>
  <method name="PictureOf"><arg type="t" direction="in" name="id"/><arg type="ay" direction="out" name="png"/></method>
  <method name="AddKey"><arg type="s" direction="in" name="accelerator"/><arg type="u" direction="out" name="key"/></method>
  <method name="RemoveKey"><arg type="u" direction="in" name="key"/></method>
  <signal name="Ready"/>
  <signal name="Key"><arg type="u" name="key"/><arg type="b" name="down"/></signal>
  <method name="Bar"><arg type="s" direction="in" name="wishes"/></method>
  <method name="Typing"><arg type="s" direction="out" name="state"/></method>
  <method name="Commit"><arg type="s" direction="in" name="text"/><arg type="b" direction="out" name="done"/></method>
  <method name="Keys"><arg type="a(ub)" direction="in" name="keys"/></method>
  <method name="Point"><arg type="d" direction="in" name="x"/><arg type="d" direction="in" name="y"/></method>
  <method name="Button"><arg type="u" direction="in" name="button"/><arg type="b" direction="in" name="down"/></method>
  <method name="Wheel"><arg type="s" direction="in" name="way"/><arg type="u" direction="in" name="clicks"/></method>
</interface></node>`;

const {CONTROL_MASK, SHIFT_MASK, MOD1_MASK, MOD4_MASK} = Clutter.ModifierType;
const HELD = CONTROL_MASK | SHIFT_MASK | MOD1_MASK | MOD4_MASK;
const now = () => GLib.get_monotonic_time();
const seat = () => (Clutter.get_default_backend?.() ?? global.stage.get_context().get_backend()).get_default_seat();
const isBig = w => w.is_maximized ? w.is_maximized() : w.get_maximized() === Meta.MaximizeFlags.BOTH;
const anyBig = w => w.is_maximized ? w.maximized_horizontally || w.maximized_vertically : w.get_maximized() !== 0;
const grow = w => w.is_maximized ? w.maximize() : w.maximize(Meta.MaximizeFlags.BOTH);
const shrink = w => w.is_maximized ? w.unmaximize() : w.unmaximize(Meta.MaximizeFlags.BOTH);
const box = r => [r.x, r.y, r.width, r.height];
const KINDS = [Meta.WindowType.NORMAL, Meta.WindowType.DIALOG, Meta.WindowType.MODAL_DIALOG, Meta.WindowType.UTILITY];

/** Who may ask. A program has to show the token once, which is in a file that only this user's programs can open. After that its connection
 *  is known until it goes away.
 *
 *  Why like this: anything on the session bus could call us, and what we offer (reading titles, pressing keys) is just what Wayland keeps from
 *  programs. Programs in a sandbox (Flatpak, Snap) may reach the bus, but not this file, so they stay outside. Checking the caller's name or program
 *  instead would be weaker: anybody can take a free bus name, and the program is just "python3". A program without a sandbox, run by the user, can read
 *  the token. That is no new hole: it could as well change this extension, or ~/.bashrc.
 *  The token is new each time the extension is switched on, also after the screen was locked. The other way round, a caller is safe from an impostor
 *  because it talks to org.gnome.Shell itself: no other program can own that name while the shell runs. */
class Guests {
    constructor(gone) {
        this._gone = gone;
        this._names = new Map();
        this._file = Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_runtime_dir(), 'terppilot-shell-token']));
        const random = Gio.File.new_for_path('/dev/urandom').read(null);
        const bytes = random.read_bytes(32, null).toArray();
        random.close(null);
        this._token = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
        this._file.replace_contents(new TextEncoder().encode(this._token), null, false, Gio.FileCreateFlags.PRIVATE | Gio.FileCreateFlags.REPLACE_DESTINATION, null);
    }

    welcome(token, name) {
        if (token !== this._token)
            throw new Error('that is not the token');
        if (!this._names.has(name))
            this._names.set(name, Gio.bus_watch_name(Gio.BusType.SESSION, name, Gio.BusNameWatcherFlags.NONE, null, () => this._leave(name)));
    }

    knows(name) {
        return this._names.has(name);
    }

    _leave(name) {
        Gio.bus_unwatch_name(this._names.get(name));
        this._names.delete(name);
        this._gone(name);
    }

    destroy() {
        for (const id of this._names.values())
            Gio.bus_unwatch_name(id);
        this._names.clear();
        try {
            this._file.delete(null);
        } catch {
            // Somebody took it away already.
        }
    }
}

/** Global shortcuts. The shell says when one goes down, but only GNOME 49 and later say when it is let go. So we look: while it is held,
 *  its modifiers are down, and it repeats like any key. */
class Shortcuts {
    constructor(tell) {
        this._tell = tell;
        this._keys = new Map();                 // action: {owner, name, mods, down, last}
        this._timer = 0;
        this._settings = new Gio.Settings({schema_id: 'org.gnome.desktop.peripherals.keyboard'});
        this._signals = [global.display.connect('accelerator-activated', (_d, action) => this._pressed(action))];
        this._told = GObject.signal_lookup('accelerator-deactivated', Meta.Display) !== 0;
        if (this._told)
            this._signals.push(global.display.connect('accelerator-deactivated', (_d, action) => this._released(action)));
    }

    add(accelerator, owner) {
        const action = global.display.grab_accelerator(accelerator, Meta.KeyBindingFlags.NONE);
        if (action === Meta.KeyBindingAction.NONE)
            throw new Error('that shortcut is taken by something else, or it is not one');
        const name = Meta.external_binding_name_for_action(action);
        Main.wm.allowKeybinding(name, Shell.ActionMode.ALL);
        const has = part => new RegExp(`<(${part})>`, 'i').test(accelerator);
        const mods = (has('ctrl|control|primary') ? CONTROL_MASK : 0) | (has('shift') ? SHIFT_MASK : 0) | (has('alt|mod1') ? MOD1_MASK : 0) | (has('super|mod4') ? MOD4_MASK : 0);
        this._keys.set(action, {owner, name, mods, down: 0, last: 0});
        return action;
    }

    remove(action, owner) {
        const k = this._keys.get(action);
        if (!k || k.owner !== owner)
            return;
        this._keys.delete(action);
        global.display.ungrab_accelerator(action);
        Main.wm.allowKeybinding(k.name, Shell.ActionMode.NONE);
    }

    drop(owner) {
        for (const [action, k] of [...this._keys]) {
            if (k.owner === owner)
                this.remove(action, owner);
        }
    }

    _pressed(action) {
        const k = this._keys.get(action);
        if (!k)
            return;
        k.last = now();
        if (k.down) {                           // it repeats, so it is still held
            k.repeats = true;
            return;
        }
        k.down = k.last;
        k.repeats = false;
        this._tell(k.owner, action, true);
        if (!this._timer)
            this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 25, () => this._look());
    }

    _released(action) {
        const k = this._keys.get(action);
        if (k?.down) {
            k.down = 0;
            this._tell(k.owner, action, false);
        }
    }

    _look() {
        const held = global.get_pointer()[2], t = now();
        const repeat = this._settings.get_boolean('repeat');
        const first = this._settings.get_uint('delay') * 1000 + 250000, next = Math.max(this._settings.get_uint('repeat-interval') * 4000, 200000);
        let waiting = false;
        for (const [action, k] of this._keys) {
            if (!k.down)
                continue;
            const quiet = this._told ? false : repeat ? t - k.last > (k.repeats ? next : first) : !k.mods;
            if ((held & k.mods) !== k.mods || quiet) {
                this._released(action);
            } else {
                waiting = true;
            }
        }
        if (waiting)
            return GLib.SOURCE_CONTINUE;
        this._timer = 0;
        return GLib.SOURCE_REMOVE;
    }

    destroy() {
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
        this._signals.forEach(id => global.display.disconnect(id));
        for (const [action, k] of [...this._keys])
            this.remove(action, k.owner);
        this._settings = null;
    }
}

/** Keys and the mouse, as if they came from a second keyboard and a second mouse. Whatever is still down when its owner goes away is let go. */
class Fingers {
    constructor() {
        this._down = new Map();                 // "k30" or "b1": owner
        this._key = 0;                          // when the last key was sent
        this._text = 0;                         // when text was handed over that the app has not answered yet
        this._answer = 0;
        this._lag = 0;
        this._timer = 0;
        this._signal = Main.inputMethod.connect('cursor-location-changed', () => {
            this._answer = now();
            if (this._text)
                this._lag = this._answer - this._text;
            this._text = 0;
        });
    }

    /** Keys and whole text reach an app in different ways, and it takes text at once but keeps a key for a moment. So text that comes after a key waits:
     *  until the app has told where its cursor is after the text before, and then as long as that took. */
    async gap() {
        if (now() - this._key < 500000 && !this._timer) {
            await new Promise(resolve => {
                // Low, so that it does not get in the way of what it waits for.
                this._timer = GLib.timeout_add(GLib.PRIORITY_LOW, 4, () => {
                    const t = now(), busy = this._text && this._answer && t - this._text < 400000;
                    if (busy || t - Math.max(this._key, this._answer) < Math.min(150000, Math.max(25000, this._lag)))
                        return GLib.SOURCE_CONTINUE;
                    this._timer = 0;
                    resolve();
                    return GLib.SOURCE_REMOVE;
                });
            });
        }
        this._key = 0;
        this._text = now();
    }

    /** Another window: nobody knows yet how fast it is, and whether it tells where its cursor is. */
    elsewhere() {
        this._text = this._answer = this._lag = 0;
    }

    /** On a PC without a keyboard the apps get to know of one only now, and miss the first keys if those come at once. */
    wake() {
        if (this._keys)
            return false;
        this._device('keys');
        return true;
    }

    _device(kind) {
        const field = `_${kind}`;
        this[field] ??= seat().create_virtual_device(kind === 'keys' ? Clutter.InputDeviceType.KEYBOARD_DEVICE : Clutter.InputDeviceType.POINTER_DEVICE);
        return this[field];
    }

    key(code, down, owner) {
        if (code < 1 || code > 767)
            throw new Error('there is no such key');
        this._device('keys').notify_key(now(), code, down ? Clutter.KeyState.PRESSED : Clutter.KeyState.RELEASED);
        this._key = now();
        this._note(`k${code}`, down, owner);
    }

    button(button, down, owner) {
        if (button < 1 || button > 9)
            throw new Error('there is no such mouse button');
        this._device('mouse').notify_button(now(), button, down ? Clutter.ButtonState.PRESSED : Clutter.ButtonState.RELEASED);
        this._note(`b${button}`, down, owner);
    }

    _note(what, down, owner) {
        if (down)
            this._down.set(what, owner);
        else
            this._down.delete(what);
    }

    point(x, y) {
        this._device('mouse').notify_absolute_motion(now(), x, y);
    }

    wheel(way, clicks) {
        const to = {up: Clutter.ScrollDirection.UP, down: Clutter.ScrollDirection.DOWN, left: Clutter.ScrollDirection.LEFT, right: Clutter.ScrollDirection.RIGHT}[way];
        if (to === undefined)
            throw new Error('the wheel turns up, down, left or right');
        for (let i = 0; i < Math.min(clicks, 100); i++)
            this._device('mouse').notify_discrete_scroll(now(), to, Clutter.ScrollSource.WHEEL);
    }

    drop(owner = null) {
        for (const [what, whose] of [...this._down]) {
            if (owner && whose !== owner)
                continue;
            if (what[0] === 'k')
                this.key(Number(what.slice(1)), false, whose);
            else
                this.button(Number(what.slice(1)), false, whose);
        }
    }

    destroy() {
        this.drop();
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
        Main.inputMethod.disconnect(this._signal);
        this._keys = null;
        this._mouse = null;
    }
}

/** TerpPilot's own bar: above the others, on every workspace, in its place, and not in alt-tab or the overview.
 *  Wishes: {id: app id, title: "" or exactly this title, x, y} or {id, at: "bottom"|"top"|"bottom right"|..., margin}, focus: false keeps the cursor where it was. */
class Bar {
    constructor(owner, wishes) {
        this.owner = owner;
        this._wishes = wishes;
        this._windows = new Map();              // window: its signals
        this._last = global.display.focus_window;
        this._signals = [
            global.display.connect('window-created', (_d, w) => this._watch(w, false)),
            global.display.connect('notify::focus-window', () => this._focused()),
            global.display.connect('grab-op-end', (_d, w) => {
                const b = this._windows.get(w);
                if (b)
                    b.dragged = true;           // where the user puts it, it stays
            }),
        ];
        for (const a of global.get_window_actors())
            this._watch(a.meta_window, true);
    }

    _watch(w, there) {
        if (this._windows.has(w))
            return;
        const b = {there, mine: false, dragged: false, idle: 0, signals: []};
        this._windows.set(w, b);
        b.signals = [
            w.connect('notify::wm-class', () => this._dress(w)),
            w.connect('notify::title', () => this._dress(w)),
            w.connect('shown', () => this._shown(w)),
            w.connect('size-changed', () => this._place(w)),
            w.connect('unmanaging', () => this._leave(w)),
        ];
        this._dress(w);
    }

    _matches(w) {
        const {id, title} = this._wishes;
        return [w.get_wm_class(), w.get_gtk_application_id()].includes(id) && (!title || w.get_title() === title);
    }

    _dress(w) {
        const b = this._windows.get(w), mine = this._matches(w);
        if (mine === b.mine || !b.there)        // before it is shown it has no place among the others yet
            return;
        b.mine = mine;
        if (mine) {
            w.make_above();
            w.stick();
            // The switchers and the overview are JavaScript and ask for this property, which programs on Wayland have no way to set.
            w.hide_from_window_list?.();        // GNOME 49
            Object.defineProperty(w, 'skip_taskbar', {value: true, configurable: true});
            this._place(w);
        } else {
            this._undress(w);
        }
    }

    _undress(w) {
        delete w.skip_taskbar;
        w.show_in_window_list?.();
        w.unmake_above();
        w.unstick();
    }

    _shown(w) {
        this._windows.get(w).there = true;
        this._dress(w);
        if (!this._windows.get(w).mine)
            return;
        this._place(w);
        if (this._wishes.focus === false && global.display.focus_window === w)
            this._last?.focus(global.get_current_time());
    }

    _focused() {
        const w = global.display.focus_window;
        if (w && !this._matches(w))
            this._last = w;
    }

    _place(w) {
        const b = this._windows.get(w);
        if (!b.mine || b.dragged || b.idle)
            return;
        // Not in the middle of a change of its size.
        b.idle = GLib.idle_add(GLib.PRIORITY_HIGH_IDLE, () => {
            b.idle = 0;
            const {x, y, at, margin = 24} = this._wishes, r = w.get_frame_rect();
            if (!r.width)
                return GLib.SOURCE_REMOVE;
            let to = [x, y];
            if (at) {
                const a = Main.layoutManager.getWorkAreaForMonitor(this._wishes.monitor ?? Main.layoutManager.primaryIndex);
                to = [at.includes('left') ? a.x + margin : at.includes('right') ? a.x + a.width - r.width - margin : a.x + Math.round((a.width - r.width) / 2),
                    at.includes('top') ? a.y + margin : at.includes('bottom') ? a.y + a.height - r.height - margin : a.y + Math.round((a.height - r.height) / 2)];
            }
            if (Number.isFinite(to[0]) && Number.isFinite(to[1]) && (to[0] !== r.x || to[1] !== r.y))
                w.move_frame(true, Math.round(to[0]), Math.round(to[1]));
            return GLib.SOURCE_REMOVE;
        });
    }

    _leave(w) {
        const b = this._windows.get(w);
        if (b.idle)
            GLib.source_remove(b.idle);
        b.signals.forEach(id => w.disconnect(id));
        this._windows.delete(w);
        if (this._last === w)
            this._last = null;
    }

    destroy() {
        this._signals.forEach(id => global.display.disconnect(id));
        for (const [w, b] of [...this._windows]) {
            this._leave(w);
            if (b.mine)
                this._undress(w);
        }
        this._last = null;
    }
}

export default class TerpPilotShell extends Extension {
    enable() {
        this._focused = 0;
        this._signal = global.display.connect('notify::focus-window', () => {
            this._focused = now();
            this._fingers.elsewhere();
        });
        this._before = new WeakMap();           // window: where it stood before we moved it
        this._bar = null;
        this._fingers = new Fingers();
        this._shortcuts = new Shortcuts((owner, action, down) =>
            Gio.DBus.session.emit_signal(owner, PATH, NAME, 'Key', new GLib.Variant('(ub)', [action, down])));
        this._guests = new Guests(name => this._gone(name));
        // Every method goes through one door, which asks who it is.
        const door = {};
        for (const method of Gio.DBusNodeInfo.new_for_xml(IFACE).interfaces[0].methods)
            door[`${method.name}Async`] = (args, call) => this._answer(method, args, call);
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, door);
        this._dbus.export(Gio.DBus.session, PATH);
        Gio.DBus.session.emit_signal(null, PATH, NAME, 'Ready', null);          // TerpPilot asks for its shortcuts again, after the screen was locked
    }

    disable() {
        global.display.disconnect(this._signal);
        this._dbus.unexport();
        this._dbus = null;
        this._bar?.destroy();
        this._bar = null;
        this._shortcuts.destroy();
        this._shortcuts = null;
        this._fingers.destroy();
        this._fingers = null;
        this._guests.destroy();
        this._guests = null;
        this._before = null;
    }

    async _answer(method, args, call) {
        const who = call.get_sender();
        try {
            if (method.name === 'Hello')
                this._guests.welcome(args[0], who);
            else if (!this._guests.knows(who))
                throw new Error('say Hello first, with the token');
            const out = await this[method.name](who, ...args);
            const kind = method.out_args.map(a => a.signature).join('');
            // A picture goes out as it is: made into an array first, it would take the shell a second.
            call.return_value(!kind ? null : kind === 'ay' ? GLib.Variant.new_tuple([GLib.Variant.new_from_bytes(new GLib.VariantType('ay'), out, true)]) : new GLib.Variant(`(${kind})`, [out]));
        } catch (e) {
            call.return_dbus_error(`${NAME}.Error`, `${e.message ?? e}`);
        }
    }

    _gone(who) {
        this._shortcuts.drop(who);
        this._fingers.drop(who);
        if (this._bar?.owner === who) {
            this._bar.destroy();
            this._bar = null;
        }
    }

    _window(id) {
        const w = global.get_window_actors().map(a => a.meta_window).find(m => m.get_id() === id);
        if (!w)
            throw new Error('that window is gone');
        return w;
    }

    Hello(_who, _token) {
        return JSON.stringify({version: VERSION});
    }

    // ---- windows

    List() {
        const tracker = Shell.WindowTracker.get_default(), focus = global.display.focus_window, space = global.workspace_manager.get_active_workspace();
        const all = global.get_window_actors().map(a => a.meta_window).filter(w => KINDS.includes(w.get_window_type()) && !w.is_override_redirect() && w.get_frame_rect().width > 0);
        return JSON.stringify(global.display.sort_windows_by_stacking(all).reverse().map(w => {
            const app = tracker.get_window_app(w), id = app?.get_id() ?? '';
            return {
                id: w.get_id(), pid: w.get_pid(), app_id: id.startsWith('window:') ? '' : id.replace(/\.desktop$/, ''), app: app?.get_name() ?? '',
                wm_class: w.get_wm_class() ?? '', gtk_id: w.get_gtk_application_id() ?? '', title: w.get_title() ?? '',
                frame: box(w.get_frame_rect()), buffer: box(w.get_buffer_rect()), monitor: w.get_monitor(),
                workspace: w.is_on_all_workspaces() ? -1 : w.get_workspace()?.index() ?? -1, here: w.located_on_workspace(space),
                minimized: w.minimized, maximized: isBig(w), fullscreen: w.is_fullscreen(), focused: w === focus, above: w.is_above(),
                parent: w.get_transient_for()?.get_id() ?? 0, x11: w.get_client_type() === Meta.WindowClientType.X11,
            };
        }));
    }

    Activate(_who, id) {
        Main.activateWindow(this._window(id));
    }

    Act(_who, id, what) {
        const w = this._window(id), i = w.get_monitor(), a = w.get_work_area_for_monitor(i), r = w.get_frame_rect();
        const put = (...to) => JSON.stringify(this._put(w, ...to));
        const part = /^(left|right) (half|third|two thirds)$/.exec(what);
        if (part) {
            const width = Math.round(a.width * {half: 1 / 2, third: 1 / 3, 'two thirds': 2 / 3}[part[2]]);
            return put(part[1] === 'left' ? a.x : a.x + a.width - width, a.y, width, a.height);
        }
        switch (what) {
        case 'minimize':
            if (!w.can_minimize())
                throw new Error('that window cannot be minimized');
            w.minimize();
            break;
        case 'maximize':
            if (!w.can_maximize())
                throw new Error('that window cannot be maximized');
            if (w.minimized)
                w.unminimize();
            if (w.is_fullscreen())
                w.unmake_fullscreen();
            grow(w);
            break;
        case 'restore':
            if (w.minimized) {
                Main.activateWindow(w);
            } else if (w.is_fullscreen()) {
                w.unmake_fullscreen();
            } else if (anyBig(w)) {
                shrink(w);
            } else if (this._before.has(w)) {
                w.move_resize_frame(true, ...this._before.get(w));
                this._before.delete(w);
            } else {
                throw new Error('I did not move that window');
            }
            break;
        case 'fullscreen':
            if (w.minimized)
                w.unminimize();
            w.make_fullscreen();
            break;
        case 'leave fullscreen':
            w.unmake_fullscreen();
            break;
        case 'close':
            if (!w.can_close())
                throw new Error('that window has no close button');
            w.delete(global.get_current_time());
            break;
        case 'other screen': {
            const n = global.display.get_n_monitors();
            if (n < 2)
                throw new Error('there is only one screen');
            const o = w.get_work_area_for_monitor((i + 1) % n);
            if (anyBig(w) || w.is_fullscreen()) {
                w.move_to_monitor((i + 1) % n);
                break;
            }
            const width = Math.min(r.width, o.width), height = Math.min(r.height, o.height);
            const along = (v, free, room) => free > 1 ? Math.min(1, Math.max(0, v / free)) * room : 0;      // as far from the edges as before
            return put(o.x + along(r.x - a.x, a.width - r.width, o.width - width), o.y + along(r.y - a.y, a.height - r.height, o.height - height), width, height);
        }
        default:
            throw new Error(`I can't do ${JSON.stringify(what.slice(0, 40))} with a window`);
        }
        return '';
    }

    _put(w, ...to) {
        if (!w.allows_move())
            throw new Error('that window does not let itself be moved');
        if (w.minimized)
            w.unminimize();
        if (w.is_fullscreen())
            w.unmake_fullscreen();
        if (anyBig(w))
            shrink(w);
        if (!this._before.has(w))
            this._before.set(w, box(w.get_frame_rect()));
        to = to.map(Math.round);
        w.move_resize_frame(true, ...to);
        return to;
    }

    Move(_who, id, x, y, width, height) {
        if (width < 1 || height < 1)
            throw new Error('a window needs a size');
        this._put(this._window(id), x, y, width, height);
    }

    Screens() {
        const first = global.display.get_primary_monitor();
        const all = Main.layoutManager.monitors.map((m, i) => ({index: i, frame: [m.x, m.y, m.width, m.height], free: box(Main.layoutManager.getWorkAreaForMonitor(i)), scale: m.geometryScale ?? 1}));
        return JSON.stringify([...all.filter(m => m.index === first), ...all.filter(m => m.index !== first)]);
    }

    // ---- pictures. They go back over the bus and are never written to a file

    Picture(_who, x, y, width, height) {
        const [right, bottom] = global.display.get_size();
        [x, y, width, height] = width > 0 && height > 0 ? [Math.max(0, x), Math.max(0, y), Math.min(right, x + width) - Math.max(0, x), Math.min(bottom, y + height) - Math.max(0, y)] : [0, 0, right, bottom];
        if (width < 1 || height < 1)
            throw new Error('that place is not on the screen');
        const shot = new Shell.Screenshot(), out = Gio.MemoryOutputStream.new_resizable();
        return new Promise((good, bad) => shot.screenshot_area(x, y, width, height, out, (_s, result) => {
            try {
                shot.screenshot_area_finish(result);
                out.close(null);
                good(out.steal_as_bytes());
            } catch (e) {
                bad(e);
            }
        }));
    }

    /** One window, also when others lie over it. */
    PictureOf(_who, id) {
        const actor = this._window(id).get_compositor_private(), content = actor.paint_to_content(null);
        if (!content)
            throw new Error('that window cannot be seen now');
        const out = Gio.MemoryOutputStream.new_resizable(), texture = content.get_texture();
        return new Promise((good, bad) => Shell.Screenshot.composite_to_stream(texture, 0, 0, texture.get_width(), texture.get_height(), 1, null, 0, 0, 1, out, (_s, result) => {
            try {
                Shell.Screenshot.composite_to_stream_finish(result);
                out.close(null);
                good(out.steal_as_bytes());
            } catch (e) {
                bad(e);
            }
        }));
    }

    // ---- shortcuts and the bar

    AddKey(who, accelerator) {
        return this._shortcuts.add(accelerator, who);
    }

    RemoveKey(who, action) {
        this._shortcuts.remove(action, who);
    }

    Bar(who, wishes) {
        const w = JSON.parse(wishes);
        this._bar?.destroy();
        this._bar = w.id ? new Bar(who, w) : null;
    }

    // ---- keys and the mouse

    /** What somebody needs to know who wants to type: the keyboard layout, Caps Lock, what the user holds down, whether text can be handed over whole,
     *  for how many milliseconds the window in front has been there, and whether our keyboard was plugged in just now. */
    Typing() {
        const fresh = this._fingers.wake();
        const source = Keyboard.getInputSourceManager().currentSource, s = seat();
        return JSON.stringify({layout: source?.xkbId ?? source?.id ?? 'us', kind: source?.type ?? 'xkb', caps: s.get_keymap().get_caps_lock_state(), held: (global.get_pointer()[2] & HELD) !== 0, whole: this._takesText(), focused: Math.round((now() - this._focused) / 1000), fresh});
    }

    _takesText() {
        return !!Main.inputMethod?.currentFocus && !global.stage.key_focus;
    }

    /** Hands text over the way an input method does: any language, whatever the layout is. False when the window does not take it like that. */
    async Commit(_who, text) {
        await this._fingers.gap();
        if (!this._takesText())
            return false;
        Main.inputMethod.commit(text);
        return true;
    }

    Keys(who, keys) {
        for (const [code, down] of keys)
            this._fingers.key(code, down, who);
    }

    Point(_who, x, y) {
        this._fingers.point(x, y);
    }

    Button(who, button, down) {
        this._fingers.button(button, down, who);
    }

    Wheel(_who, way, clicks) {
        this._fingers.wheel(way, clicks);
    }
}
