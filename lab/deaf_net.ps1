# The same practice window as lab/deaf_window.py, made with WPF or WinForms.   pwsh -STA -File lab/deaf_net.ps1 wpf|forms FILE
param([string]$Kind, [string]$File)
$S = [ordered]@{ up = 0; chord = 0; text = ""; click = 0; hwnd = 0; came = 0; spot = @(0, 0) }
function Note { $n = "$File.new"; [IO.File]::WriteAllText($n, ($S | ConvertTo-Json -Compress)); foreach ($i in 1..50) { try { [IO.File]::Move($n, $File, $true); break } catch { Start-Sleep -Milliseconds 4 } } }
if ($Kind -eq "wpf") {
    Add-Type -AssemblyName PresentationFramework
    $w = [Windows.Window]@{ Title = "Deaf wpf"; Left = 100; Top = 100; Width = 500; Height = 200; ShowActivated = $false }
    $p = [Windows.Controls.StackPanel]::new(); $t = [Windows.Controls.TextBox]::new(); $b = [Windows.Controls.Button]@{ Content = "Press" }
    [void]$p.Children.Add($t); [void]$p.Children.Add($b); $w.Content = $p
    $w.Add_PreviewKeyDown({ if ($_.Key -eq "Up") { $S.up++; Note } elseif ($_.Key -eq "S" -and [Windows.Input.Keyboard]::Modifiers -eq "Control") { $S.chord++; Note } })
    $t.Add_TextChanged({ $S.text = $t.Text; Note }); $b.Add_Click({ $S.click++; Note }); $w.Add_Activated({ $S.came++; Note })
    $w.Add_ContentRendered({ [void]$t.Focus(); $q = $b.PointToScreen([Windows.Point]::new($b.ActualWidth / 2, $b.ActualHeight / 2)); $S.spot = @([int]$q.X, [int]$q.Y); $S.hwnd = [int64][Windows.Interop.WindowInteropHelper]::new($w).Handle; Note })
    [void]$w.ShowDialog()
} else {
    Add-Type -AssemblyName System.Windows.Forms
    $w = [Windows.Forms.Form]@{ Text = "Deaf forms"; StartPosition = "Manual"; Left = 100; Top = 100; Width = 500; Height = 200; KeyPreview = $true }
    $t = [Windows.Forms.TextBox]@{ Left = 20; Top = 20; Width = 200 }; $b = [Windows.Forms.Button]@{ Text = "Press"; Left = 20; Top = 60; Width = 100; Height = 30 }; $w.Controls.AddRange(@($t, $b))
    $w.Add_KeyDown({ if ($_.KeyCode -eq "Up") { $S.up++; Note } elseif ($_.KeyCode -eq "S" -and $_.Control) { $S.chord++; Note } })
    $t.Add_TextChanged({ $S.text = $t.Text; Note }); $b.Add_Click({ $S.click++; Note }); $w.Add_Activated({ $S.came++; Note })
    $w.Add_Shown({ $q = $b.PointToScreen([Drawing.Point]::new($b.Width / 2, $b.Height / 2)); $S.spot = @($q.X, $q.Y); $S.hwnd = [int64]$w.Handle; Note }); [Windows.Forms.Application]::Run($w)
}
