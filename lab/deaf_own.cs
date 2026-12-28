// A practice program that never reads its mail: it asks Windows itself which keys and which mouse button are down, as many games and drawing tools do.
//     csc /nologo /out:deaf_own.exe lab/deaf_own.cs        deaf_own.exe state|raw|mouse FILE
// A hidden desktop has no keyboard and no mouse. What they would say comes as a message there (see lab/deaf_window.py), and only while the window is "in front".
using System; using System.IO; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
class Deaf {
    delegate IntPtr Proc(IntPtr h, uint m, IntPtr a, IntPtr b);
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct Class { public uint style; public Proc does; public int more, extra; public IntPtr of, icon, cursor, back; public string menu, name; }
    [StructLayout(LayoutKind.Sequential)] struct Msg { public IntPtr h; public uint m; public IntPtr a, b; public uint t; public int x, y; }
    [StructLayout(LayoutKind.Sequential)] struct Device { public ushort page, use; public uint flags; public IntPtr target; }
    [StructLayout(LayoutKind.Sequential)] struct Paint { public IntPtr dc; public int erase, l, t, r, b, x, y; [MarshalAs(UnmanagedType.ByValArray, SizeConst = 32)] public byte[] z; }
    [DllImport("user32", CharSet = CharSet.Unicode)] static extern ushort RegisterClassW(ref Class c);
    [DllImport("user32", CharSet = CharSet.Unicode)] static extern IntPtr CreateWindowExW(uint x, string c, string t, uint s, int l, int o, int w, int h, IntPtr p, IntPtr m, IntPtr i, IntPtr n);
    [DllImport("user32")] static extern IntPtr DefWindowProcW(IntPtr h, uint m, IntPtr a, IntPtr b);
    [DllImport("user32")] static extern int GetMessageW(out Msg m, IntPtr h, uint a, uint b);
    [DllImport("user32")] static extern IntPtr DispatchMessageW(ref Msg m);
    [DllImport("user32")] static extern bool ShowWindow(IntPtr h, int n);
    [DllImport("user32")] static extern bool InvalidateRect(IntPtr h, IntPtr r, bool e);
    [DllImport("user32")] static extern IntPtr SetTimer(IntPtr h, IntPtr n, uint ms, IntPtr f);
    [DllImport("user32")] static extern short GetAsyncKeyState(int k);
    [DllImport("user32")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] static extern bool RegisterRawInputDevices(Device[] d, uint n, uint size);
    [DllImport("user32")] static extern uint GetRawInputData(IntPtr h, uint what, byte[] to, ref uint size, uint head);
    [DllImport("user32", CharSet = CharSet.Unicode)] static extern uint RegisterWindowMessageW(string s);
    [DllImport("user32")] static extern IntPtr BeginPaint(IntPtr h, out Paint p);
    [DllImport("user32")] static extern bool EndPaint(IntPtr h, ref Paint p);
    [DllImport("gdi32", CharSet = CharSet.Unicode)] static extern bool TextOutW(IntPtr dc, int x, int y, string s, int n);
    static uint real = RegisterWindowMessageW("TerpPilotLabHardware"); static string kind, file; static bool front; static Proc keep; static IntPtr top;
    static int up, chord, click; static string text = ""; static HashSet<int> down = new HashSet<int>();
    static void Note() {
        File.WriteAllText(file + ".new", "{\"up\":" + up + ",\"chord\":" + chord + ",\"text\":\"" + text + "\",\"click\":" + click + ",\"hwnd\":" + top + ",\"came\":0}");
        for (int i = 0; i < 50; i++) try { if (File.Exists(file)) File.Replace(file + ".new", file, null); else File.Move(file + ".new", file); break; } catch (IOException) { System.Threading.Thread.Sleep(4); }
        InvalidateRect(top, IntPtr.Zero, true);
    }
    static void Key(int k, bool on) {
        if (!on) { down.Remove(k); return; }
        if (!down.Add(k)) return;
        if (kind == "mouse") { if (k == 1000 + 0x201 || k == 1) { click++; Note(); } return; }
        if (k == 1000 + 0x201 || k == 1) { click++; Note(); }
        else if (k == 83 && down.Contains(17)) { chord++; Note(); }
        else if (k == 38) { up++; Note(); }
        else if (k >= 65 && k <= 90) { text += (char)(k + 32); Note(); }
    }
    static IntPtr Does(IntPtr h, uint m, IntPtr a, IntPtr b) {
        if (m == real) { if ((int)a == 999) front = b != IntPtr.Zero; else if (front) Key((int)a, b != IntPtr.Zero); else if (b == IntPtr.Zero) down.Remove((int)a); return IntPtr.Zero; }
        if (m == 0x113 && kind != "raw" && GetForegroundWindow() == h) foreach (int k in new[] { 1, 17, 38, 65, 83 }) Key(k, (GetAsyncKeyState(k) & 0x8000) != 0);
        if (m == 0xFF) { uint n = 0; GetRawInputData(b, 0x10000003, null, ref n, 24); var d = new byte[n]; if (GetRawInputData(b, 0x10000003, d, ref n, 24) == n && d[0] == 1) Key(BitConverter.ToUInt16(d, 30), (d[26] & 1) == 0); }
        if (m == 0xF) { Paint p; var dc = BeginPaint(h, out p); string s = "up " + up + "   saved " + chord + "   pressed " + click + "   " + text; TextOutW(dc, 20, 20, s, s.Length); EndPaint(h, ref p); return IntPtr.Zero; }
        if (m == 2) Environment.Exit(0);
        return DefWindowProcW(h, m, a, b);
    }
    static void Main(string[] a) {
        kind = a[0]; file = a[1]; keep = Does; var c = new Class { does = keep, back = (IntPtr)6, name = "DeafOwn" + kind }; RegisterClassW(ref c);
        top = CreateWindowExW(0, c.name, "Deaf " + kind, 0xCF0000, 100, 100, 520, 200, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero); ShowWindow(top, 4);
        if (kind == "raw") RegisterRawInputDevices(new[] { new Device { page = 1, use = 6, target = top } }, 1, (uint)Marshal.SizeOf(typeof(Device))); else SetTimer(top, (IntPtr)1, 10, IntPtr.Zero);
        Note(); Msg m; while (GetMessageW(out m, IntPtr.Zero, 0, 0) > 0) DispatchMessageW(ref m);
    }
}
