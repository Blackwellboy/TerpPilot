# A practice editor and a practice form that save in different ways: at once, late, never, only half, or with a no. The true state is the file itself.
param([Parameter(Mandatory)][string]$State, [Parameter(Mandatory)][string]$File, [string]$Kind = 'fine', [int]$X = 80, [int]$Y = 80)
$parts = 'System.Windows.Forms', 'System.Drawing', 'System.ComponentModel.Primitives', 'System.Windows.Forms.Primitives', 'System.Runtime', 'System.Drawing.Primitives', 'System.Runtime.InteropServices', 'System.Threading', 'System.Threading.Thread', 'System.Collections', 'System.Text.RegularExpressions', 'System.Linq', 'System.Private.Windows.Core'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -ReferencedAssemblies $parts -TypeDefinition @'
using System; using System.IO; using System.Drawing; using System.Windows.Forms; using System.Runtime.InteropServices;
public class SavePad : Form {
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool AppendMenuW(IntPtr m, uint f, IntPtr id, string t);
  [DllImport("user32.dll")] static extern IntPtr CreateMenu(); [DllImport("user32.dll")] static extern IntPtr CreatePopupMenu(); [DllImport("user32.dll")] static extern bool SetMenu(IntPtr h, IntPtr m);
  protected override bool ShowWithoutActivation { get { return true; } }
  string kind, file, state; bool dirty, form, loading; int presses; TextBox text, city, nights; ComboBox land; Label status;
  T Put<T>(T c, string name, int x, int y, int w, int h) where T : Control { c.Name = name; c.SetBounds(x, y, w, h); if (!(c is Label)) c.AccessibleName = name; Controls.Add(c); return c; }
  public SavePad(string kind, string file, string state, int x, int y) {
    this.kind = kind; this.file = file; this.state = state; StartPosition = FormStartPosition.Manual; Location = new Point(x, y); ClientSize = new Size(520, 300);
    form = kind.StartsWith("form"); loading = true;
    if (form) {
      Put(new Label { Text = "City" }, "l1", 10, 14, 70, 20); city = Put(new TextBox(), "City", 90, 10, 200, 24); Put(new Label { Text = "Nights" }, "l2", 10, 48, 70, 20); nights = Put(new TextBox { Text = "3" }, "Nights", 90, 44, 200, 24);
      Put(new Label { Text = "Country" }, "l3", 10, 82, 70, 20); land = Put(new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList }, "Country", 90, 78, 200, 24); land.Items.AddRange(new object[] { "Italy", "France" }); land.SelectedIndex = 0; city.Text = "Old town";
      var b = Put(new Button { Text = "Save" }, "Save", 90, 116, 90, 30); b.Click += (s, e) => Save(false);
      city.TextChanged += (s, e) => Touch(); nights.TextChanged += (s, e) => Touch(); land.SelectedIndexChanged += (s, e) => { if (!loading) nights.Text = "1"; Touch(); };
    } else { text = Put(new TextBox { Multiline = true, Text = File.Exists(file) ? File.ReadAllText(file) : "" }, "Text", 10, 10, 500, 240); text.TextChanged += (s, e) => Touch(); }
    status = Put(new Label { Text = kind == "stale" ? "Saved" : "Ready" }, "status", 10, 266, 500, 22); loading = false; Named();
  }
  protected override void OnHandleCreated(EventArgs e) {
    base.OnHandleCreated(e); IntPtr bar = CreateMenu(), f = CreatePopupMenu();
    AppendMenuW(f, 0, (IntPtr)101, "&Save\tCtrl+S"); AppendMenuW(f, 0, (IntPtr)102, "Save &As...\tCtrl+Shift+S"); AppendMenuW(f, 0, (IntPtr)103, "Save and &close"); AppendMenuW(f, 0, (IntPtr)104, "E&xit"); AppendMenuW(bar, 0x10, f, "&File"); SetMenu(Handle, bar);
  }
  protected override void WndProc(ref Message m) { if (m.Msg == 0x111 && m.LParam == IntPtr.Zero) { int n = (int)m.WParam & 0xFFFF; if (n == 101) { Save(false); return; } if (n == 103) { Save(true); return; } if (n == 104) { Close(); return; } } base.WndProc(ref m); }
  bool Marks { get { return kind != "plain" && kind != "deadplain" && kind != "status" && kind != "stale" && kind != "statuslie" && !form; } }
  void Touch() { if (loading) return; dirty = true; Named(); }
  void Named() { string shown = kind == "as" && !File.Exists(file) ? "Untitled" : kind == "as" ? "Untitled" : kind == "status" || kind == "stale" || form ? "" : kind == "name" ? Path.GetFileName(file) : file; Text = (dirty && Marks ? "*" : "") + (shown == "" ? "Travel book" : shown + " - Pad"); }
  string Now { get { return form ? city.Text + "|" + nights.Text + "|" + land.Text : text.Text; } }
  void Write() { File.WriteAllText(file, Now); dirty = false; if (kind == "as") { Text = Path.GetFileName(file) + " - Pad"; } else Named(); }
  void Later(int ms, Action a) { var t = new Timer { Interval = ms }; t.Tick += (s, e) => { t.Stop(); a(); }; t.Start(); }
  void Box(string said) { MessageBox.Show(this, said, "Pad"); }
  void Told() { File.WriteAllText(state, "{\"presses\":" + presses + ",\"at\":" + DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() + "}"); }
  void Save(bool close) {
    presses++; Told();
    switch (kind) {
      case "dead": case "deadplain": case "stale": break;
      case "late2": Later(2000, Write); break;
      case "busy8": status.Text = "Saving..."; Later(8000, () => { Write(); status.Text = "Ready"; }); break;
      case "silent8": Later(8000, Write); break;
      case "hang": System.Threading.Thread.Sleep(2600); Write(); break;
      case "readonly": Box("The file is read-only. Nothing was saved."); break;
      case "full": File.WriteAllText(file, ""); Later(300, () => Box("There is not enough space on the disk.")); break;
      case "line": status.Text = "Not saved: the book is locked."; break;
      case "busyline": case "formbusy": if (presses == 1) status.Text = "NOT saved, the file is busy, press Save again"; else { Write(); status.Text = "Saved"; } break;
      case "busybox": if (presses == 1) Box("This file is in use by another program."); else Write(); break;
      case "real": try { Write(); } catch (Exception e) { Box(e.Message); } break;      // what Windows itself says about this file
      case "conflict": status.Text = "Somebody changed this file in another window. Reload it first."; break;
      case "early": dirty = false; Named(); Later(1000, () => { dirty = true; Named(); Box("The file could not be written."); }); break;
      case "starlie": dirty = false; Named(); break;
      case "statuslie": status.Text = "Saved"; break;
      case "status": Write(); status.Text = "Saved " + DateTime.Now.ToString("HH:mm"); break;
      case "closelost": break;
      case "half": File.WriteAllText(file, Now.Substring(0, 5)); break;
      case "formdont": if (!Keep()) { Close(); return; } Write(); break;
      case "formcrash": Environment.Exit(-1073741819); break;
      case "as": Ask(); return;
      case "formred": if (!System.Text.RegularExpressions.Regex.IsMatch(nights.Text, "^\\d+$")) { status.Text = "Nights must be a number."; status.ForeColor = Color.Red; } else { Write(); status.Text = "Saved"; } break;
      case "form": Write(); status.Text = "Saved"; break;
      default: Write(); break;
    }
    if (close) Close();
  }
  bool Keep() {
    var d = new Form { Text = "Travel book", ClientSize = new Size(360, 110), StartPosition = FormStartPosition.CenterParent }; d.Controls.Add(new Label { Text = "Keep what you changed?", Bounds = new Rectangle(10, 14, 330, 24) });
    foreach (var (name, left, r) in new[] { ("Save", 10, DialogResult.Yes), ("Don't save", 120, DialogResult.No) }) { var b = new Button { Text = name, AccessibleName = name, DialogResult = r }; b.SetBounds(left, 56, 100, 30); d.Controls.Add(b); }
    return d.ShowDialog(this) == DialogResult.Yes;
  }
  void Ask() {
    var d = new Form { Text = "Save under which name", ClientSize = new Size(360, 110), StartPosition = FormStartPosition.CenterParent }; var n = new TextBox { AccessibleName = "File name" }; n.SetBounds(10, 14, 330, 24); var b = new Button { Text = "Save", AccessibleName = "Save" }; b.SetBounds(10, 56, 90, 30);
    b.Click += (s, e) => { if (File.Exists(file) && MessageBox.Show(d, Path.GetFileName(file) + " already exists. Replace it?", "Pad", MessageBoxButtons.YesNo) != DialogResult.Yes) return; Write(); d.Close(); };
    d.Controls.Add(n); d.Controls.Add(b); d.ShowDialog(this);
  }
}
'@
$form = [SavePad]::new($Kind, $File, $State, $X, $Y)
$form.add_Shown({ '{"presses":0,"at":0}' | Set-Content -LiteralPath $State -Encoding utf8 }); [void]$form.ShowDialog()
