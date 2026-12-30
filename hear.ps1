# hear.ps1 <folder>: writes what Windows' offline recogniser hears in each wav, as name<TAB>text
param($d)
Add-Type -AssemblyName System.Speech
Get-ChildItem "$d\*.wav" | ForEach-Object {
  $r = New-Object System.Speech.Recognition.SpeechRecognitionEngine; $r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar)); $r.SetInputToWaveFile($_.FullName)
  $t = @(); try { while ($x = $r.Recognize()) { $t += $x.Text } } catch {}; $r.Dispose(); "$($_.BaseName)`t$($t -join ' ')" }
