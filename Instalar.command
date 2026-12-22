#!/bin/bash
set -eu
trap 'echo "Não foi possível concluir. Consulte o README."; read -r || true' ERR
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ "$(uname -m)" != arm64 ]] || ! command -v brew >/dev/null; then
  echo "Requer Apple Silicon e Homebrew (https://brew.sh)."
  read -r || true
  exit 1
fi
echo "Instalar componentes locais via Homebrew, Python e Hugging Face?"
read -r -p "Digite S para continuar. " ok
[[ "$ok" == [sS] ]] || exit 0
for item in python@3.12 ffmpeg ffmpeg-full whisper.cpp yt-dlp deno; do
  brew list --versions "$item" >/dev/null || brew install "$item"
done
motor="$HOME/.local/share/cortes-studio/engine"
dados="$HOME/Documents/Cortes Studio"
mkdir -p "$motor/assets/models" "$dados/work/CortesLive"
[[ -x "$motor/.venv/bin/python" ]] || python3.12 -m venv "$motor/.venv"
"$motor/.venv/bin/python" -m pip install requests numpy opencv-python Pillow onnxruntime
"$motor/.venv/bin/python" -m pip install kaldi-native-fbank psutil pycapcut==0.0.4 || echo "Confira os recursos opcionais em Diagnóstico."
baixar_modelo(){
  [[ -s "$2" ]] && return 0
  curl -fL --retry 2 "$1" -o "$2.part"
  mv "$2.part" "$2"
}
baixar_modelo https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin "$dados/work/CortesLive/rapido.bin"
baixar_modelo https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx "$motor/assets/models/face_detection_yunet_2023mar.onnx"
app="Cortes Studio.app"
if [[ ! -d "$app" ]]; then
  echo "Compile o app conforme o README ou use o DMG."
elif [[ -e "/Applications/$app" || ! -w /Applications ]]; then
  echo "Componentes prontos. Feche o app e arraste a nova versão para Aplicativos pelo Finder."
  open .
else
  ditto "$app" "/Applications/$app"
  open "/Applications/$app"
fi
