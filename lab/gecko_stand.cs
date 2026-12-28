// A stand-in for a Firefox window, for lab/gecko_test.py: the same kind of window, and the same tree as Firefox tells Windows, with the same names, ids, gaps and habits.
// It is built after Mozilla's source, see gecko.py. It is not Firefox: what this cannot show is in lab/firefox_test.py, which needs the real one.
//   firefox.exe STATE.json [private]
using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Runtime.InteropServices; using System.Text; using System.Windows; using System.Windows.Automation; using System.Windows.Automation.Provider;

class Node : IRawElementProviderFragmentRoot, IValueProvider, ISelectionItemProvider, IInvokeProvider, IScrollItemProvider {
    static int next = 1; readonly int number = next++;
    public string Name = "", Id = "", Class = "", Text; public ControlType Kind = ControlType.Pane; public Rect Box; public bool Scrolls, Doc; public double Rolled;          // Box: inside of what it stands in
    public Node Up; public List<Node> Kids = new List<Node>(); public Func<bool> Picked, Behind; public Action Press; public bool Fixed, Locked;
    public Node Add(Node k) { k.Up = this; Kids.Add(k); return k; }
    public IEnumerable<Node> All() { return new[] { this }.Concat(Kids.SelectMany(k => k.All())); }
    public Rect Place { get { if (Up == null) { Win.RECT r; Win.GetWindowRect(Stand.Window, out r); return new Rect(r.l, r.t, r.r - r.l, r.b - r.t); }
        var p = Up.Place; return new Rect(p.X + Box.X, p.Y + Box.Y - (Fixed ? 0 : Up.Rolled), Box.Width, Box.Height); } }
    public bool Off { get { for (var n = this; n != null; n = n.Up) { if (n.Behind != null && n.Behind()) return true; if (n != this && n.Scrolls && !n.Place.IntersectsWith(Place)) return true; } return false; } }
    public Node Hit(Point p) { if (Behind != null && Behind() || !Place.Contains(p) && Scrolls) return null; foreach (var k in Enumerable.Reverse(Kids)) { var h = k.Hit(p); if (h != null) return h; } return Place.Contains(p) ? this : null; }
    public double Tall { get { return Kids.Count == 0 ? 0 : Kids.Max(k => k.Box.Bottom) + 10; } }
    public void Roll(double to) { Rolled = Math.Max(0, Math.Min(to, Math.Max(0, Tall - Box.Height))); Stand.Save(); }
    // what every part tells
    public object GetPropertyValue(int p) {
        if (p == 30024) return "Gecko"; if (p == 30003) return Kind.Id; if (p == 30005) return Name; if (p == 30011) return Id == "" ? null : Id; if (p == 30012) return Class == "" ? null : Class;
        if (p == 30022) return Off; if (p == 30010) return true; if (p == 30009) return Text != null && !Doc || Press != null; if (p == 30016 || p == 30017) return true; if (p == 30019) return false;
        if (p == 30008) return Stand.Focus == this && Win.GetActiveWindow() == Stand.Window; return null; }          // only while the window is the active one, as in Firefox
    public object GetPatternProvider(int p) { if (p == 10002) return Text != null ? this : null; if (p == 10010) return Picked != null ? this : null; if (p == 10000) return Press != null && Picked == null ? this : null; return p == 10017 && Up != null ? this : null; }
    public IRawElementProviderSimple HostRawElementProvider { get { return Up == null ? AutomationInteropProvider.HostProviderFromHandle(Stand.Window) : null; } }
    public ProviderOptions ProviderOptions { get { return ProviderOptions.ServerSideProvider | ProviderOptions.UseComThreading; } }
    public Rect BoundingRectangle { get { return Place; } } public IRawElementProviderFragmentRoot FragmentRoot { get { return Stand.Root; } }
    public IRawElementProviderSimple[] GetEmbeddedFragmentRoots() { return null; } public int[] GetRuntimeId() { return new[] { AutomationInteropProvider.AppendRuntimeId, number }; }
    public IRawElementProviderFragment Navigate(NavigateDirection d) {
        if (d == NavigateDirection.Parent) return Up; if (d == NavigateDirection.FirstChild) return Kids.FirstOrDefault(); if (d == NavigateDirection.LastChild) return Kids.LastOrDefault();
        if (Up == null) return null; var i = Up.Kids.IndexOf(this) + (d == NavigateDirection.NextSibling ? 1 : -1); return i >= 0 && i < Up.Kids.Count ? Up.Kids[i] : null; }
    public void SetFocus() { Stand.Focus = this; } public IRawElementProviderFragment ElementProviderFromPoint(double x, double y) { return Hit(new Point(x, y)) ?? this; } public IRawElementProviderFragment GetFocus() { return Stand.Focus; }
    // what can be done with it
    public bool IsReadOnly { get { return Doc || Locked; } } public string Value { get { return Text ?? ""; } }
    public void SetValue(string v) { if (Doc) throw new InvalidOperationException(); if (Class != "area") v = v.Replace("\r", "").Replace("\n", ""); if (Locked) v = v.ToUpper() + "!"; Text = v; Stand.Did("set " + Name + "=" + v); }
    public bool IsSelected { get { return Picked(); } } public IRawElementProviderSimple SelectionContainer { get { return Up; } } public void Select() { Press(); } public void AddToSelection() { } public void RemoveFromSelection() { }
    public void Invoke() { Stand.Did("asked " + Name); }          // nobody presses like this here
    public void ScrollIntoView() { for (var n = Up; n != null; n = n.Up) if (n.Scrolls && !Fixed) { var p = Place; var o = n.Place; if (p.Bottom > o.Bottom || p.Top < o.Top) n.Roll(n.Rolled + (p.Top + p.Bottom - o.Top - o.Bottom) / 2); } }          // what is out of sight comes to the middle
}

static class Win {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int l, t, r, b; } [StructLayout(LayoutKind.Sequential)] public struct POINT { public int x, y; } [StructLayout(LayoutKind.Sequential)] public struct MSG { public IntPtr h; public uint m; public IntPtr w, l; public uint t; public POINT p; }
    public delegate IntPtr Proc(IntPtr h, uint m, IntPtr w, IntPtr l);
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] public struct CLASS { public uint style; public Proc proc; public int a, b; public IntPtr inst, icon, cursor, back; public string menu, name; }
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern ushort RegisterClassW(ref CLASS c); [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr CreateWindowExW(int ex, string c, string t, uint s, int x, int y, int w, int h, IntPtr p, IntPtr m, IntPtr i, IntPtr z);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr DefWindowProcW(IntPtr h, uint m, IntPtr w, IntPtr l); [DllImport("user32.dll")] public static extern int GetMessageW(out MSG m, IntPtr h, uint a, uint b); [DllImport("user32.dll")] public static extern bool TranslateMessage(ref MSG m);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr DispatchMessageW(ref MSG m); [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r); [DllImport("user32.dll")] public static extern IntPtr GetActiveWindow(); [DllImport("user32.dll")] public static extern short GetKeyState(int k); [DllImport("user32.dll")] public static extern void PostQuitMessage(int c);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool SetWindowTextW(IntPtr h, string t); [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p); [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}

static class Stand {
    public static IntPtr Window; public static Node Root, Focus, Deck, Strip, Bar; static readonly List<Node> tabs = new List<Node>(), docs = new List<Node>(); static int now; static readonly List<string> did = new List<string>(); static string file, tail; static bool fresh; static Win.Proc keep; static Node question;
    public static void Did(string what) { did.Add(what); Save(); }
    static string Quote(string s) { return "\"" + s.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", "\\n") + "\""; }
    public static void Save() { var all = docs[now].All().Concat(new[] { Bar }).Where(n => n.Text != null && !n.Doc).Select(n => Quote(n.Name) + ":" + Quote(n.Text));
        File.WriteAllText(file + ".new", "{\"window\":" + Window + ",\"tab\":" + now + ",\"tabs\":" + tabs.Count + ",\"rolled\":[" + string.Join(",", docs.Select(d => (int)d.Rolled)) + "],\"list\":" + (int)docs[now].Kids.Where(k => k.Scrolls).Select(k => k.Rolled).FirstOrDefault() + ",\"boxes\":{" + string.Join(",", all) + "},\"did\":[" + string.Join(",", did.Select(Quote)) + "]}"); File.Copy(file + ".new", file, true); }
    static void Show(int i) { now = i; Focus = null; for (var k = 0; k < docs.Count; k++) docs[k].Up.Class = "browserSidebarContainer" + (k == i ? " deck-selected" : ""); Title(); Save(); }          // so it marks the page he sees
    static void Title() { Root.Name = docs[now].Name + tail; Bar.Text = docs[now].Text; Win.SetWindowTextW(Window, Root.Name); }
    static Node Tab(Node into, string name, string url) {
        var panel = Deck.Add(new Node { Id = "panel-" + docs.Count, Box = new Rect(0, 0, 1000, 640) }); var doc = panel.Add(new Node { Kind = ControlType.Document, Name = name, Text = url, Doc = true, Scrolls = true, Box = new Rect(0, 0, 1000, 640) });
        docs.Add(doc); panel.Behind = () => docs[now] != doc;
        var t = into.Add(new Node { Kind = ControlType.TabItem, Name = name, Class = "tabbrowser-tab", Box = new Rect(180 * tabs.Count, 0, 180, 40) }); tabs.Add(t); t.Picked = () => docs[now] == doc; t.Press = () => Show(docs.IndexOf(doc));
        t.Add(new Node { Kind = ControlType.Button, Name = "Mute tab", Class = "tab-audio-button", Box = new Rect(100, 10, 20, 20), Press = () => Did("muted " + name) });
        t.Add(new Node { Kind = ControlType.Button, Name = "Close tab", Class = "tab-close-button close-icon", Box = new Rect(150, 10, 20, 20), Press = () => { var i = docs.IndexOf(doc); Did("closed " + name); tabs.RemoveAt(i); docs.RemoveAt(i); t.Up.Kids.Remove(t); Deck.Kids.Remove(panel); Show(Math.Min(i, docs.Count - 1)); } });
        return doc; }
    static Node Part(Node into, ControlType kind, string name, double x, double y, double wide, double high, string id = "") {
        var n = into.Add(new Node { Kind = kind, Name = name, Id = id, Box = new Rect(x, y, wide, high) }); if (kind == ControlType.Button) n.Press = () => Did("pressed " + name); if (kind == ControlType.Edit || kind == ControlType.ComboBox) n.Text = ""; return n; }
    static void Page(Node d, string name) {
        Part(d, ControlType.Text, "This is " + name, 20, 10, 400, 30); Part(d, ControlType.Button, "Order", 20, 60, 100, 30); Part(d, ControlType.Button, "Only " + name, 140, 60, 140, 30); Part(d, ControlType.Edit, "Your name", 20, 110, 300, 30);
        var area = Part(d, ControlType.Edit, "Message", 20, 160, 300, 80); area.Class = "area"; var no = Part(d, ControlType.Edit, "Shouts", 350, 110, 200, 30); no.Locked = true;          // a page that changes what is put into it
        var pick = Part(d, ControlType.ComboBox, "Colour", 20, 260, 200, 30); pick.Text = "red"; var list = Part(pick, ControlType.List, "", 0, 0, 0, 0); foreach (var c in new[] { "red", "green", "blue" }) { var o = Part(list, ControlType.ListItem, c, 0, 0, 0, 0); o.Behind = () => true; o.Picked = () => pick.Text == c; o.Press = () => { pick.Text = c; Did("chose " + c); }; }
        var ask = Part(d, ControlType.Button, "Ask me", 300, 60, 100, 30); ask.Press = () => { Did("pressed Ask me"); Question(d.Up); };
        var inner = Part(d, ControlType.List, "", 600, 60, 300, 200); inner.Scrolls = true; for (var i = 0; i < 40; i++) Part(inner, ControlType.ListItem, "Row " + i, 0, 30 * i, 280, 28);
        var foot = Part(d, ControlType.Text, "Always at the bottom", 0, 610, 1000, 30); foot.Fixed = true; for (var i = 0; i < 60; i++) Part(d, ControlType.Text, "Line " + i + " of " + name, 20, 320 + 40 * i, 500, 30); }
    static void Question(Node panel) {
        var frame = panel.Add(new Node { Class = "dialogFrame", Box = new Rect(300, 150, 400, 160) }); question = frame.Add(new Node { Kind = ControlType.Document, Doc = true, Text = "chrome://global/content/commonDialog.xhtml", Name = "", Box = new Rect(0, 0, 400, 160) }); Part(question, ControlType.Text, "Really delete the whole folder?", 20, 20, 360, 30);
        foreach (var x in new[] { "OK", "Cancel" }) { var b = Part(question, ControlType.Button, x, x == "OK" ? 40 : 220, 100, 120, 30); var said = x; b.Press = () => { panel.Kids.Remove(frame); question = null; Did("answered " + said); }; } Save(); }
    static IntPtr Go(IntPtr h, uint m, IntPtr w, IntPtr l) {
        if (m == 0x3D && (int)(long)l == AutomationInteropProvider.RootObjectId) return AutomationInteropProvider.ReturnRawElementProvider(h, w, l, Root);
        if (m == 0x201) { var p = new Win.POINT { x = (short)((long)l & 0xFFFF), y = (short)((long)l >> 16 & 0xFFFF) }; Win.ClientToScreen(h, ref p); var n = Root.Hit(new Point(p.x, p.y)); while (n != null && n.Press == null && n.Text == null) n = n.Up; Focus = n; fresh = n == Bar; if (n != null && n.Press != null) n.Press(); return IntPtr.Zero; }
        if (m == 0x102) { var c = (char)(long)w; if (Focus != null && Focus.Text != null && !Focus.Doc && c >= ' ' && !(Focus.Locked && Focus.Text.Length > 2)) { Focus.Text = (fresh ? "" : Focus.Text) + c; fresh = false; if (Focus != Bar) Save(); } return IntPtr.Zero; }          // a file for each letter of an address would take longer than the address
        if (m == 0x100) { if ((int)w == 13 && Focus == Bar) { var d = docs[now]; d.Text = Bar.Text; d.Name = "Went to " + Bar.Text; if (d.Text.EndsWith("blank")) d.Kids.Clear(); tabs[now].Name = d.Name; Title(); Did("went " + d.Text); }
            else if ((int)w == 65 && Win.GetKeyState(17) < 0) fresh = Focus != null && Focus.Text != null; else if ((int)w == 13 && Focus != null && Focus.Class == "area") { Focus.Text = (fresh ? "" : Focus.Text) + "\n"; fresh = false; Save(); } else Did("key " + (int)w); return IntPtr.Zero; }          // all of it is marked, so the next letter takes its place
        if (m == 0x20A) { var n = Root.Hit(new Point((short)((long)l & 0xFFFF), (short)((long)l >> 16 & 0xFFFF))); while (n != null && !n.Scrolls) n = n.Up; if (n != null) n.Roll(n.Rolled - (short)((long)w >> 16 & 0xFFFF)); return IntPtr.Zero; }
        if (m == 0x319) { Did("app " + ((long)l >> 16 & 0xFFF)); return new IntPtr(1); } if (m == 2) Win.PostQuitMessage(0); return Win.DefWindowProcW(h, m, w, l); }
    [STAThread] static void Main(string[] a) {
        Win.SetProcessDPIAware(); file = a[0]; tail = a.Contains("private") ? " \u2014 Mozilla Firefox Private Browsing" : " \u2014 Mozilla Firefox"; keep = Go;
        Root = new Node { Kind = ControlType.Window }; var top = Root.Add(new Node { Id = "navigator-toolbox", Kind = ControlType.ToolBar, Box = new Rect(8, 32, 1000, 80) }); Strip = top.Add(new Node { Id = "tabbrowser-tabs", Kind = ControlType.Tab, Box = new Rect(0, 0, 1000, 40) });
        var pinned = Strip.Add(new Node { Id = "pinned-tabs-container", Kind = ControlType.Group, Box = new Rect(0, 0, 180, 40) }); var loose = Strip.Add(new Node { Id = "tabbrowser-arrowscrollbox", Kind = ControlType.Group, Box = new Rect(0, 0, 1000, 40) });
        Bar = top.Add(new Node { Id = "urlbar", Kind = ControlType.Group, Box = new Rect(100, 42, 700, 34) }).Add(new Node { Id = "urlbar-input", Name = "Search or enter address", Kind = ControlType.Edit, Text = "", Box = new Rect(0, 0, 700, 34) }); Deck = Root.Add(new Node { Id = "tabbrowser-tabpanels", Box = new Rect(8, 112, 1000, 640) });
        var side = Root.Add(new Node { Id = "sidebar", Kind = ControlType.Document, Doc = true, Text = "chrome://browser/content/places/historySidebar.xhtml", Name = "", Box = new Rect(1008, 112, 8, 640) }); for (var i = 0; i < 9; i++) Part(side, ControlType.Text, "Visited " + i, 0, 30 * i, 8, 28);          // pages he had open lately, beside the page
        foreach (var n in new[] { "Mail", "Notes", "Shop" }) Page(Tab(n == "Mail" ? pinned : loose, n, "https://" + n.ToLower() + ".example.com/" + (n == "Shop" ? "cart" : "")), n);
        var c = new Win.CLASS { proc = keep, name = "MozillaWindowClass", back = new IntPtr(6) }; Win.RegisterClassW(ref c); Window = Win.CreateWindowExW(0, c.name, "", 0x10CF0000, 60, 60, 1016, 760, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero); Show(1);
        Win.MSG g; while (Win.GetMessageW(out g, IntPtr.Zero, 0, 0) > 0) { Win.TranslateMessage(ref g); Win.DispatchMessageW(ref g); } }
}
