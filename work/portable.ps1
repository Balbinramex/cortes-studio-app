$ErrorActionPreference = 'Stop'
$runtime = "$PWD\pacote\runtime"
New-Item -ItemType Directory $runtime | Out-Null
foreach ($file in 'python.exe','pythonw.exe','*.dll','DLLs','Lib','tcl','LICENSE.txt') {
  Copy-Item "$env:pythonLocation\$file" $runtime -Recurse
}
Remove-Item "$runtime\Lib\site-packages" -Recurse -Force
python -m pip install --no-compile --target "$runtime\Lib\site-packages" -r requirements-windows.txt pycapcut==0.0.4
if ($LASTEXITCODE) { throw 'Dependências Python' }
choco install ffmpeg deno yt-dlp -y --no-progress
if ($LASTEXITCODE) { throw 'Ferramentas de vídeo' }
foreach ($name in 'ffmpeg','ffprobe','deno','yt-dlp') {
  $exe = Get-ChildItem "$env:ChocolateyInstall\lib" -Recurse -Filter "$name.exe" | Where-Object { $_.FullName -match '\\(ffmpeg|deno|yt-dlp)\\' } | Select-Object -First 1
  if (!$exe) { throw "Ausente $name" }
  Copy-Item $exe.FullName $runtime
}
