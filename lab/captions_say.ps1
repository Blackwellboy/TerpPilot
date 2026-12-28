# Computer-made speech with the time of every word, written to files. Nothing is played.
# -Rows: a file with name<tab>ssml in each row. Beside every name.wav lies name.txt: seconds<tab>word
param([string]$Out, [string]$Rows, [string]$Voice = 'Zira')
Add-Type -AssemblyName System.Speech
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($row in Get-Content -LiteralPath $Rows -Encoding UTF8) {
  $name, $ssml = $row -split "`t", 2
  if (-not $ssml) { continue }
  $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
  $s.SelectVoice(($s.GetInstalledVoices().VoiceInfo.Name -like "*$Voice*")[0])
  $s.SetOutputToWaveFile("$Out\$name.wav", $f)
  $global:times = New-Object System.Collections.Generic.List[string]
  $hook = Register-ObjectEvent -InputObject $s -EventName SpeakProgress -Action { $global:times.Add([string]::Format([Globalization.CultureInfo]::InvariantCulture, "{0:0.000}`t{1}", $EventArgs.AudioPosition.TotalSeconds, $EventArgs.Text)) }
  $done = $s.SpeakSsmlAsync("<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'>$ssml</speak>")
  while (-not $done.IsCompleted) { Start-Sleep -Milliseconds 50 }
  Start-Sleep -Milliseconds 300
  Unregister-Event -SourceIdentifier $hook.Name
  $s.Dispose()
  [IO.File]::WriteAllLines("$Out\$name.txt", $global:times)
}
