param([Parameter(Mandatory)][string]$State, [int]$X, [int]$Y)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$form = [Windows.Forms.Form]::new()
$form.Text = 'Schedule Practice'
$form.StartPosition = [Windows.Forms.FormStartPosition]::Manual
$form.Location = [Drawing.Point]::new($X, $Y)
$form.ClientSize = [Drawing.Size]::new(430, 440)
$months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.Split(' ')
$fields = @()
function Save-ScheduleValues {
    $snapshot = [ordered]@{}
    foreach ($control in $fields) { $snapshot[$control.AccessibleName] = $control.Text }
    [IO.File]::WriteAllText($State, ($snapshot | ConvertTo-Json -Compress))
}
for ($index = 0; $index -lt 12; $index++) {
    $name = $months[$index]
    $yPos = 12 + 34*$index
    $label = [Windows.Forms.Label]::new()
    $label.Location = [Drawing.Point]::new(26, $yPos)
    $label.Text = $name
    $box = [Windows.Forms.TextBox]::new()
    $box.Location = [Drawing.Point]::new(165, $yPos)
    $box.Width = 204
    $box.AccessibleName = $name
    $box.Text = '09:00'
    $fields += $box
    $box.add_TextChanged({ Save-ScheduleValues })
    $form.Controls.Add($label)
    $form.Controls.Add($box)
}
$form.add_Shown({ Save-ScheduleValues })
[Windows.Forms.Application]::Run($form)
