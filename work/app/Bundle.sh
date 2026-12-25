#!/bin/bash
set -eu
dest="work/kit0911/Cortes Studio.app/Contents"
mkdir -p "$dest/MacOS" "$dest/Resources/Motor"
cp work/app/Studio work/app/TextoPost work/app/Editor "$dest/MacOS/"
mkdir -p work/app/App.iconset work/clang
for script in icone packicon; do
  xcrun swift -module-cache-path "$PWD/work/clang" "work/app/$script.swift"
done
cp work/app/App.icns "$dest/Resources/"
cp work/CortesLive/{ponte_mcp,sincronia,telefone,acesso_youtube,corrigir,panda,redacao,palavras,curadoria,montagem,painel,locutor,windows,atualizar,live,editorial,estilos,motion,pagina,foco,arquivo,referencia,reprise,sequencia,banco,camadas}.py work/CortesLive/{Iniciar.command,editor.txt,telefone.html,painel.html,Cortes-Studio.svg} "$dest/Resources/Motor/"
python3 work/CortesLive/atualizar.py manifesto > "$dest/Resources/Motor/origem.json"
cat > "$dest/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>com.balbinramex.cortesstudio</string>
<key>CFBundleName</key><string>Cortes Studio</string>
<key>CFBundleDisplayName</key><string>Cortes Studio</string>
<key>CFBundleExecutable</key><string>Studio</string>
<key>CFBundleIconFile</key><string>App.icns</string>
<key>CFBundleVersion</key><string>19</string>
<key>CFBundleShortVersionString</key><string>0.9.11</string>
<key>LSMultipleInstancesProhibited</key><true/>
<key>CFBundleDevelopmentRegion</key><string>pt_BR</string>
<key>NSHighResolutionCapable</key><true/>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>NSPrincipalClass</key><string>NSApplication</string>
<key>NSDocumentsFolderUsageDescription</key><string>Para ler as gravações selecionadas e salvar os cortes e textos do projeto.</string>
</dict></plist>
PLIST
if [[ -n "${CORTES_DADOS:-}" ]]; then
  plutil -insert CortesDataPath -string "$CORTES_DADOS" "$dest/Info.plist"
fi
if [[ -n "${CORTES_ENGINE:-}" ]]; then
  plutil -insert CortesEnginePath -string "$CORTES_ENGINE" "$dest/Info.plist"
fi
plutil -lint "$dest/Info.plist"
codesign --force --sign - "$dest/MacOS/TextoPost"
codesign --force --sign - "$dest/MacOS/Editor"
codesign --force --sign - "work/kit0911/Cortes Studio.app"
codesign --verify --deep --strict --verbose=2 "work/kit0911/Cortes Studio.app"
