# A practice window for pointing: buttons, a list, a box to write in and words to copy. Writes what happened to a JSON file, and where everything is.
param([Parameter(Mandatory)][string]$State, [int]$X = 1000, [int]$Y = 120)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -ReferencedAssemblies System.Windows.Forms, System.ComponentModel.Primitives, System.Windows.Forms.Primitives -TypeDefinition @'
public class PointForm : System.Windows.Forms.Form { protected override bool ShowWithoutActivation { get { return true; } } }
'@
Add-Type -Name Dpi -Namespace Point -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'; [void][Point.Dpi]::SetProcessDPIAware()
$form = [PointForm]::new(); $form.Text = 'Point Window'; $form.StartPosition = 'Manual'; $form.Location = [Drawing.Point]::new($X, $Y); $form.ClientSize = [Drawing.Size]::new(460, 400)
$script:did = [System.Collections.ArrayList]@()
function Add-Control($type, $name, $x, $y, $w, $h, $text) { $c = New-Object "System.Windows.Forms.$type"; $c.Name = $name; if ($text) { $c.Text = $text }; $c.SetBounds($x, $y, $w, $h); $form.Controls.Add($c); $c }
function Save-State { $at = [ordered]@{}; foreach ($c in $form.Controls) { $r = $c.RectangleToScreen($c.ClientRectangle); $at[$c.Name] = @($r.X, $r.Y, $r.Width, $r.Height) }
    foreach ($i in 0..($trips.Items.Count - 1)) { $r = $trips.RectangleToScreen($trips.GetItemRectangle($i)); $at["trip$i"] = @($r.X, $r.Y, $r.Width, $r.Height) }
    [ordered]@{did = @($script:did); note = $note.Text; at = $at; up = $form.Visible } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$State.new" -Encoding utf8; Move-Item -Force "$State.new" $State }
function Note($what) { [void]$script:did.Add($what); Save-State }
$name = Add-Control Label 'name' 20 20 300 24 'Order 5512 for Lena Horne'
$print = Add-Control Button 'print' 20 60 120 34 'Print label'; $print.add_Click({ Note 'print' })
$remove = Add-Control Button 'remove' 160 60 120 34 'Delete order'; $remove.add_Click({ Note 'delete order' })
$trips = Add-Control ListBox 'trips' 20 110 200 120; $trips.Items.AddRange(@('Lisbon', 'Porto', 'Faro', 'Braga')); $trips.add_DoubleClick({ Note "opened $($trips.SelectedItem)" }); $trips.add_SelectedIndexChanged({ Note "chose $($trips.SelectedItem)" })
$note = Add-Control TextBox 'note' 20 250 300 28; $note.AccessibleName = 'Note'; $note.add_TextChanged({ Save-State })
$form.add_Shown({ Save-State })
$form.add_FormClosed({ [void]$script:did.Add('closed'); [ordered]@{did = @($script:did); note = ''; at = @{}; up = $false } | ConvertTo-Json | Set-Content -LiteralPath $State -Encoding utf8 })
[void]$form.ShowDialog()
