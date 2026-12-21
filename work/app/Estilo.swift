import SwiftUI
import AppKit
import CoreText
import UniformTypeIdentifiers

enum Preset: String, CaseIterable {
    case studio, limpo, impacto
    var descricao: String {
        switch self {
        case .studio: return "Movimento suave e cor personalizável nos destaques."
        case .limpo: return "Texto branco com transição discreta, sem sublinhado."
        case .impacto: return "Caixa alta com entrada rápida e destaques em amarelo."
        }
    }
}

struct Aparencia {
    var preset = Preset.studio
    var tamanho = 100
    var altura = 1250
    var fonte: URL?
    var face: CGFont?
    var erro = ""
    var destaque: Color?
    var corHex: String? {
        guard let destaque, let rgb=NSColor(destaque).usingColorSpace(.sRGB) else {return nil}
        let canais=[rgb.redComponent,rgb.greenComponent,rgb.blueComponent]
        return canais.map { String(format:"%02X",Int((min(1,max(0,$0))*255).rounded())) }.joined()
    }
    var argumentos: [String] {
        var args = ["--estilo", preset.rawValue, "--tamanho", String(tamanho), "--altura", String(altura)]
        if preset == .studio, let corHex {args += ["--cor-destaque",corHex]}
        if let fonte { args += ["--fonte-legenda", fonte.path] }
        return args
    }
    mutating func importar(_ url: URL) throws {
        let size = try url.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
        guard ["ttf", "otf"].contains(url.pathExtension.lowercased()), (1...33554432).contains(size),
              let data = CGDataProvider(url: url as CFURL), let font = CGFont(data) else {
            throw NSError(domain: "Cortes", code: 1, userInfo: [NSLocalizedDescriptionKey:
                "Selecione uma fonte TTF ou OTF válida de até 32 MB."])
        }
        fonte = url
        face = font
    }
    var amostra: Font {
        let size = CGFloat(tamanho) * (preset == .limpo ? 0.18 : 0.22)
        if let face { return Font(CTFontCreateWithGraphicsFont(face, size, nil, nil)) }
        let font = Font.custom(preset == .studio ? "Trueno-BoldItalic" : "Trueno-Bold", size: size)
        return font
    }
}

struct PainelEstilo: View {
    @Binding var estilo: Aparencia

    private func escolher() {
        let panel = NSOpenPanel()
        panel.title = "Escolha uma fonte TTF ou OTF"
        panel.allowedContentTypes = ["ttf", "otf"].compactMap { UTType(filenameExtension: $0) }
        guard panel.runModal() == .OK, let url = panel.url else { return }
        do { try estilo.importar(url); estilo.erro = "" }
        catch { estilo.erro = error.localizedDescription }
    }

    private var exemplo: some View {
        let cor: Color = estilo.preset == .impacto ? .yellow : estilo.preset == .studio ? (estilo.destaque ?? Color(red:0.624,green:0.918,blue:1)) : .white
        return ZStack {
            LinearGradient(colors: [Color(white: 0.20), Color(white: 0.055)], startPoint: .topLeading, endPoint: .bottomTrailing)
            Image(systemName: "person.fill").font(.system(size: 122)).foregroundStyle(.white.opacity(0.08)).offset(y: -28)
            Text(estilo.preset == .impacto ? "SUA IDEIA." : "Sua ideia.")
                .font(estilo.amostra).foregroundStyle(cor)
                .underline(estilo.preset == .studio).shadow(radius: 2)
                .lineLimit(1).minimumScaleFactor(0.38).frame(width: 144)
                .position(x: 81, y: CGFloat(estilo.altura) * 288 / 1920)
        }.frame(width: 162, height: 288).clipShape(RoundedRectangle(cornerRadius: 12))
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Text("Estilo dos próximos cortes").font(.headline)
                Spacer()
                Button("Restaurar padrão") { estilo = Aparencia(); estilo.erro = "" }.controlSize(.small)
            }
            HStack(alignment: .top, spacing: 18) {
                exemplo
                VStack(alignment: .leading, spacing: 12) {
                    Picker("Estilo", selection: $estilo.preset) {
                        ForEach(Preset.allCases, id: \.self) { Text($0.rawValue.capitalized).tag($0) }
                    }.pickerStyle(.segmented).labelsHidden()
                    Text(estilo.preset.descricao).foregroundStyle(.secondary).frame(height: 34, alignment: .top)
                    Divider()
                    if estilo.preset == .studio {
                        HStack {
                            ColorPicker("Destaque",selection:Binding(
                                get:{estilo.destaque ?? Color(red:0.624,green:0.918,blue:1)},
                                set:{estilo.destaque=$0}),supportsOpacity:false)
                            if let hex=estilo.corHex {
                                Text("#"+hex).font(.caption.monospaced())
                                Button("Azul padrão"){estilo.destaque=nil}
                            }
                        }
                    }
                    Text(estilo.fonte?.lastPathComponent ?? "Trueno · padrão").lineLimit(1).truncationMode(.middle)
                    HStack {
                        Button("Importar TTF ou OTF…") { escolher() }
                        if estilo.fonte != nil {
                            Button("Remover") { estilo.fonte = nil; estilo.face = nil; estilo.erro = "" }
                        }
                    }
                    if !estilo.erro.isEmpty { Text(estilo.erro).foregroundStyle(.yellow).fixedSize(horizontal: false, vertical: true) }
                    Divider()
                    Stepper("Tamanho   \(estilo.tamanho)%", value: $estilo.tamanho, in: 70...130, step: 5)
                    Text("Distância do topo   \(estilo.altura) px").monospacedDigit()
                    Slider(value: Binding(get: { Double(estilo.altura) }, set: { estilo.altura = Int($0) }), in: 600...1550, step: 25)
                }.controlSize(.small).font(.callout).frame(width: 258)
            }
            Text("Prévia aproximada. A fonte fica na sessão local. Cortes já gerados mantêm o visual original.")
                .font(.caption).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
        }.padding(20).frame(width: 478)
    }
}
