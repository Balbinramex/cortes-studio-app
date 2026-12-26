#!/bin/bash
set -e
xcrun swiftc -swift-version 5 -target "${CORTES_ARCH:-arm64}"-apple-macosx14.0 -module-cache-path "$PWD/work/clang" -parse-as-library work/app/Editor.swift -o work/app/Editor
xcrun swiftc -swift-version 5 -target "${CORTES_ARCH:-arm64}"-apple-macosx14.0 -module-cache-path "$PWD/work/clang" -parse-as-library work/app/TextoPost.swift -o work/app/TextoPost
