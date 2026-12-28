# A practice window that takes dropped files, in both ways Windows programs do it: the left half as most do today (OLE), the right half the old way (WM_DROPFILES). The strip below takes none.
param([Parameter(Mandatory)][string]$State, [int]$X = 80, [int]$Y = 80, [switch]$Plant)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -ReferencedAssemblies System.Windows.Forms, System.ComponentModel.Primitives, System.Windows.Forms.Primitives, System.Drawing.Primitives, System.Collections -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Text; using System.Windows.Forms;
public class DropForm : Form { protected override bool ShowWithoutActivation { get { return true; } } }
public class OldBox : Button {
    public System.Collections.Generic.List<string> Items = new System.Collections.Generic.List<string>();
    [DllImport("shell32")] static extern void DragAcceptFiles(IntPtr h, bool on);
    [DllImport("shell32", CharSet = CharSet.Unicode)] static extern uint DragQueryFileW(IntPtr drop, uint n, StringBuilder name, uint size);
    public event EventHandler Got;
    protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); DragAcceptFiles(Handle, true); }
    protected override void WndProc(ref Message m) {
        if (m.Msg == 0x233) { uint many = DragQueryFileW(m.WParam, 0xFFFFFFFF, null, 0);
            for (uint i = 0; i < many; i++) { var b = new StringBuilder(500); DragQueryFileW(m.WParam, i, b, 500); Items.Add(System.IO.Path.GetFileName(b.ToString())); }
            if (Got != null) Got(this, EventArgs.Empty); }
        else base.WndProc(ref m); }
}
'@
$form = [DropForm]::new(); $form.Text = 'Drop Room'; $form.StartPosition = 'Manual'; $form.Location = [Drawing.Point]::new($X, $Y); $form.ClientSize = [Drawing.Size]::new(620, 360)
$new, $old = [Windows.Forms.Button]::new(), [OldBox]::new(); $none = [Windows.Forms.Button]::new(); $n = 0; $got = [Collections.Generic.List[string]]::new()
foreach ($c in $new, $old) { $c.Name = $c.AccessibleName = $c.Text = ('Attachments', 'Old shelf')[$n]; $c.SetBounds(16 + 300 * $n, 16, 280, 240); $form.Controls.Add($c); $n++ }
$none.Name = $none.AccessibleName = $none.Text = 'Takes nothing'; $none.SetBounds(16, 280, 580, 50); $form.Controls.Add($none)
$new.AllowDrop = $true
$new.add_DragEnter({ param($s, $e) if ($e.Data.GetDataPresent('FileDrop')) { $e.Effect = 'Copy' } })
$new.add_DragDrop({ param($s, $e) foreach ($f in $e.Data.GetData('FileDrop')) { $got.Add([IO.Path]::GetFileName($f)) }; $new.Text = "$got"; Save-State })
$old.add_Got({ $old.Text = "$($old.Items)"; Save-State })
function Save-State { [ordered]@{new = @($got); old = @($old.Items) } | ConvertTo-Json | Set-Content -LiteralPath $State -Encoding utf8 }
$form.add_Shown({ Save-State })
[void]$form.ShowDialog()
