# The same thirty targets as in aim.html, in a normal window with normal buttons. It counts and judges by itself, and writes the result to a file.
#   pwsh -STA -File aim.ps1 -Kind plain [-Wait 10]        kinds: plain, moving, odd, short. There is no window with decoys: a normal button shows no colour that Windows would tell
# It begins with its button, after -Wait seconds, or when a file with the name of the result and ".go" behind it is there.
param([ValidateSet('plain','moving','odd','short')][string]$Kind = 'plain', [string]$Result = "$env:TEMP\aim-result.json", [int]$Seed = 1, [double]$Wait = 0, [int]$X = 140, [int]$Y = 90)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing, System.Drawing.Common, System.ComponentModel.Primitives, System.Windows.Forms.Primitives, System.Runtime, System.Drawing.Primitives, System.Collections, System.Linq, System.Text.Json, System.IO.FileSystem, System.Threading, System.Diagnostics.Process -TypeDefinition @'
using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.IO; using System.Linq; using System.Text.Json; using System.Windows.Forms;
public class Aim : Form {
    const int All = 30, Side = 64; readonly string kind, result; readonly int seed; readonly Random random; readonly Stopwatch clock = Stopwatch.StartNew();
    readonly List<Dictionary<string, object>> rows = new List<Dictionary<string, object>>(); readonly Label count = new Label(), end = new Label(); readonly Button start = new Button(); readonly Panel arena = new Panel();
    readonly Timer over = new Timer(), pause = new Timer(), glide = new Timer { Interval = 15 }, ready = new Timer { Interval = 30 }; Button right, wrong; Point last; double came, begun, vx, vy, px, py, was; int beside; bool on;
    protected override bool ShowWithoutActivation { get { return true; } }
    public static string Say(string kind) { return kind == "odd" ? "Press the odd numbers" : "Hit the target every time it shows up"; }
    double Now { get { return clock.Elapsed.TotalMilliseconds; } }
    public Aim(string kind, string result, int seed, double wait) {
        this.kind = kind; this.result = result; this.seed = seed; random = new Random(seed); Text = "Thirty targets in a window"; ClientSize = new Size(1000, 640); DoubleBuffered = true; Font = new Font("Segoe UI", 11);
        count.SetBounds(16, 12, 620, 28); count.Text = Say(kind); start.SetBounds(880, 8, 104, 34); start.Text = "Start"; start.Click += (s, e) => Begin(); arena.SetBounds(0, 50, 1000, 590); arena.BackColor = Color.FromArgb(28, 29, 32); end.SetBounds(24, 24, 900, 400); end.ForeColor = Color.White; end.Visible = false;
        arena.Controls.Add(end); Controls.AddRange(new Control[] { count, start, arena }); arena.MouseDown += (s, e) => { if (on) beside++; };
        over.Interval = kind == "short" ? 400 : 5000; over.Tick += (s, e) => { over.Stop(); rows.Last()["missed"] = true; Away(); Follow(); }; pause.Tick += (s, e) => { pause.Stop(); Next(); }; glide.Tick += (s, e) => Move1();
        ready.Tick += (s, e) => { if (!on && (File.Exists(result + ".go") || wait > 0 && Now > 1000 * wait)) { ready.Stop(); Begin(); } }; ready.Start();
    }
    void Begin() { if (on) return; ready.Stop(); start.Visible = false; on = true; begun = Now; Next(); }
    Point Place(Point? near, bool pair) { for (;;) { var p = new Point(4 + random.Next(arena.Width - Side - 8), 4 + random.Next(arena.Height - Side - 8)); if (near == null) return p; var d = Math.Sqrt(Math.Pow(p.X - near.Value.X, 2) + Math.Pow(p.Y - near.Value.Y, 2)); if (d > 90 && (!pair || d < 200)) return p; } }
    Button Put(Point at, string text, bool good) { var b = new Button { Text = text, Size = new Size(Side, Side), Location = at, BackColor = Color.Gainsboro, FlatStyle = FlatStyle.Flat, TabStop = false }; b.Click += (s, e) => Hit(good); arena.Controls.Add(b); return b; }
    void Next() {
        if (rows.Count == All) { End(); return; }
        var row = new Dictionary<string, object>(); last = Place(rows.Count > 0 ? last : (Point?)null, false); rows.Add(row); count.Text = rows.Count(r => r.ContainsKey("ms")) + " of " + All;
        if (kind == "odd") { right = Put(last, (2 * random.Next(50) + 1).ToString(), true); wrong = Put(Place(last, true), (2 * random.Next(50) + 2).ToString(), false); } else right = Put(last, "Target", true);
        came = Now; over.Start(); if (kind == "moving") { var way = random.NextDouble() * 2 * Math.PI; vx = 180 * Math.Cos(way); vy = 180 * Math.Sin(way); px = last.X; py = last.Y; was = Now; glide.Start(); }
    }
    void Move1() { if (right == null) return; var t = (Now - was) / 1000; was = Now; px += vx * t; py += vy * t; if (px < 0 || px > arena.Width - Side) { vx = -vx; px = Math.Max(0, Math.Min(arena.Width - Side, px)); } if (py < 0 || py > arena.Height - Side) { vy = -vy; py = Math.Max(0, Math.Min(arena.Height - Side, py)); } right.Location = new Point((int)px, (int)py); }
    void Hit(bool good) { var t = Now; var row = rows.Last(); if (!good) { row["wrong"] = (row.ContainsKey("wrong") ? (int)row["wrong"] : 0) + 1; return; } row["ms"] = Math.Round(t - came, 1); row["at"] = Math.Round(t - begun); Away(); Follow(); }
    void Away() { over.Stop(); glide.Stop(); foreach (var b in new[] { right, wrong }) if (b != null) { arena.Controls.Remove(b); var gone = b; BeginInvoke((Action)(() => gone.Dispose())); } right = wrong = null; }
    void Follow() { if (kind == "short" && rows.Count < All) { pause.Interval = 300 + random.Next(400); pause.Start(); } else Next(); }
    void End() {
        on = false; var ms = rows.Where(r => r.ContainsKey("ms")).Select(r => (double)r["ms"]).OrderBy(x => x).ToList(); var n = ms.Count; count.Text = "Finished";
        var all = new Dictionary<string, object> { ["kind"] = kind, ["window"] = true, ["said"] = Say(kind), ["targets"] = All, ["hit"] = n, ["missed"] = rows.Count(r => r.ContainsKey("missed")), ["wrong"] = rows.Sum(r => r.ContainsKey("wrong") ? (int)r["wrong"] : 0), ["beside"] = beside,
            ["all_ms"] = rows.Max(r => r.ContainsKey("at") ? (double)r["at"] : 0), ["middle_ms"] = n == 0 ? (double?)null : (ms[(n - 1) / 2] + ms[n / 2]) / 2, ["fastest_ms"] = n == 0 ? (double?)null : ms[0], ["slowest_ms"] = n == 0 ? (double?)null : ms[n - 1], ["seed"] = seed, ["page"] = new[] { arena.Width, arena.Height }, ["rows"] = rows };
        end.Text = $"Hit {n} of {All}\nMissed {all["missed"]}\nPressed the wrong one {all["wrong"]}\nPressed beside it {beside}\nFrom the first target to the last press {(double)all["all_ms"] / 1000:0.00} s\nMiddle time from its coming to the press {all["middle_ms"]:0} ms"; end.Visible = true;
        File.WriteAllText(result + ".new", JsonSerializer.Serialize(all)); File.Move(result + ".new", result, true);
    }
}
'@
$form = [Aim]::new($Kind, $Result, $Seed, $Wait); $form.StartPosition = 'Manual'; $form.Location = [Drawing.Point]::new($X, $Y); [void]$form.ShowDialog()
