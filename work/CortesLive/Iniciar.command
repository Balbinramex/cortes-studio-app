#!/bin/bash
set -eu
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
here="$PWD"
modelo="${MODELO_CORTES:-$here/rapido.bin}"
engine="${CORTES_ENGINE:-$HOME/.local/share/cortes-studio/engine}"
export PATH="$engine/.venv/bin:$PATH"
py=python3
if [[ -x "$engine/.venv/bin/python" && -r "$engine/assets/models/face_detection_yunet_2023mar.onnx" ]]; then
  py="$engine/.venv/bin/python"
  if [[ "${CORTES_FOCO:-1}" == 1 ]]; then
    export YUNET="$engine/assets/models/face_detection_yunet_2023mar.onnx"
    echo "Enquadramento automático ativo."
  else
    unset YUNET
  fi
fi
if [[ ${1:-} == "--help" || ${1:-} == "-h" ]]; then exec "$py" "$here/live.py" --help; fi
if [[ ! -f "$modelo" ]]; then
  echo "Modelo ausente. Consulte o README do Cortes Studio para preparar rapido.bin."
  exit 1
fi
if [[ $# -eq 0 ]]; then
  read -r -p "Cole o link da live pública, uma URL .m3u8 com áudio ou o caminho de um MP4 e pressione Enter. " fonte
  set -- "$fonte"
fi
exec "$py" "$here/live.py" --modelo "$modelo" "$@"
