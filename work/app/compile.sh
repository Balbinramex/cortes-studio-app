#!/bin/bash
set -eu
xcrun swiftc -swift-version 5 -target "${CORTES_ARCH:-arm64}"-apple-macosx14.0 -module-cache-path "$PWD/work/clang" -parse-as-library work/app/{Core,Atualizacao,Camadas,Estilo,Studio}.swift -o work/app/Studio >work/app/errors 2>&1 || { head -45 work/app/errors; exit 1; }
ls -lh work/app/Studio
