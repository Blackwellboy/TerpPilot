param([string]$Log)
Add-Type -AssemblyName System.Windows.Forms
$f = New-Object Windows.Forms.Form; $f.Text = 'Cover'; $f.StartPosition = 'Manual'; $f.SetBounds(300, 100, 700, 520)
$hit = { param($s, $e) [IO.File]::AppendAllText($Log, $s.Text + "`n") }
$top = New-Object Windows.Forms.Panel; $top.SetBounds(200, 60, 300, 150); $l = New-Object Windows.Forms.Label; $l.Text = 'Please wait for the update'; $l.Dock = 'Fill'; $top.Controls.Add($l); $f.Controls.Add($top)
$i = 0; foreach ($n in 'Free', 'Under', 'Dialog') { $b = New-Object Windows.Forms.Button; $b.Text = $n; $b.SetBounds((20 + 240 * ($i % 2)), (90 + 160 * [Math]::Floor($i / 2)), 100, 30); $b.Add_Click($hit); if ($n -eq 'Dialog') { $b.Add_Click({ $script:g = New-Object Windows.Forms.Form; $g.Text = 'Save changes?'; $g.StartPosition = 'Manual'; $g.SetBounds(900, 650, 260, 140); $k = New-Object Windows.Forms.Button; $k.Text = 'Keep'; $k.SetBounds(20, 20, 100, 30); $k.Add_Click($hit); $k.Add_Click({ $script:g.Close() }); $g.Controls.Add($k); $t = New-Object Windows.Forms.Timer; $t.Interval = 10; $t.Add_Tick({ $t.Stop(); [void]$g.ShowDialog($f) }); $t.Start(); $script:t = $t }) }; $f.Controls.Add($b); $i++ }
$g2 = New-Object Windows.Forms.GroupBox; $g2.Text = 'Group'; $g2.SetBounds(20, 330, 300, 120); $c = New-Object Windows.Forms.CheckBox; $c.Text = 'Tick'; $c.SetBounds(20, 40, 200, 30); $c.Add_Click($hit); $g2.Controls.Add($c); $f.Controls.Add($g2)
$p = New-Object Windows.Forms.Panel; $p.SetBounds(360, 330, 300, 80); $p.AutoScroll = $true; foreach ($k in 0..9) { $b = New-Object Windows.Forms.Button; $b.Text = "Row $k"; $b.SetBounds(10, 34 * $k, 120, 28); $b.Add_Click($hit); $p.Controls.Add($b) }; $f.Controls.Add($p)
$under = New-Object Windows.Forms.Label; $under.Text = 'Status line'; $under.SetBounds(360, 412, 300, 60); $f.Controls.Add($under)
[Windows.Forms.Application]::Run($f)
