import Combine
import SwiftUI
import AppKit

private func executarAtualizador(_ argumentos:[String], dados:URL) throws -> [String:String] {
    let tarefa = Process(), pipe = Pipe()
    let script = Bundle.main.resourceURL!.appendingPathComponent("Motor/atualizar.py")
    tarefa.executableURL = engineRoot.appendingPathComponent(".venv/bin/python")
    tarefa.arguments = ["-B",script.path] + argumentos
    var env = ProcessInfo.processInfo.environment
    env["CORTES_DADOS"] = dados.path
    env["CORTES_ENGINE"] = engineRoot.path
    env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
    tarefa.environment = env
    tarefa.standardOutput = pipe
    tarefa.standardError = FileHandle.nullDevice
    try tarefa.run()
    let resposta = pipe.fileHandleForReading.readDataToEndOfFile()
    tarefa.waitUntilExit()
    guard tarefa.terminationStatus == 0 else { throw CocoaError(.fileReadUnknown) }
    return try JSONDecoder().decode([String:String].self, from:resposta)
}

private final class EstadoAtualizacao:ObservableObject {
    @Published var consultou = false
    @Published var buscando = false
    @Published var pronta:URL?
    @Published var oferta:[String:String]?
    @Published var mostrar = false
    @Published var aviso = ""
}

struct MenuAtualizacao: View {
    @ObservedObject var store:Store
    let dados:URL
    @AppStorage("buscarAtualizacoes") private var automatica = true
    @StateObject private var ui=EstadoAtualizacao()
    private var livre:Bool { !store.active && !store.tutorial && store.layers == nil }
    var body:some View {
        Menu {
            Button("Verificar atualizações…"){ buscar(manual:true) }
                .disabled(ui.buscando || !livre || ui.pronta != nil)
            Toggle("Verificar ao abrir",isOn:$automatica)
            if let pronta = ui.pronta {
                Button("Mostrar nova versão no Finder"){ revelar(pronta) }
            }
        } label: {
            Label(store.preparando ? "Preparando…" : ui.buscando ? "Consultando…" : "Atualizações",systemImage:"arrow.triangle.2.circlepath")
        }.fixedSize().disabled(store.preparando)
        .onChange(of:livre,initial:true){_,pode in
            if pode && !ui.consultou {
                ui.consultou = true
                if automatica {buscar(manual:false)}
            }
            if pode && ui.oferta != nil { ui.mostrar = true }
        }
        .alert("Atualizar o Cortes Studio?",isPresented:$ui.mostrar,presenting:ui.oferta){ info in
            Button("Agora não",role:.cancel){ui.oferta=nil}
            Button("Baixar e preparar"){
                ui.oferta=nil
                if let sha=info["sha"], livre {preparar(sha)}
            }
        } message:{ info in
            Text(verbatim: mensagemDaOferta(info))
        }
        .alert("Atualizações",isPresented:Binding(get:{!ui.aviso.isEmpty},set:{if !$0 {ui.aviso=""}})){
            if let pronta = ui.pronta {Button("Mostrar no Finder"){revelar(pronta)}}
            Button("OK",role:.cancel){}
        } message:{ Text(ui.aviso) }
    }

    private func mensagemDaOferta(_ info: [String:String]) -> String {
        let identificador = String((info["sha"] ?? "").prefix(8))
        let resumo = info["resumo"] ?? ""
        return "GitHub · main · \(identificador)\n\n\(resumo)\n\nO Mac vai compilar uma cópia separada. Conclua a troca pelo Finder."
    }

    private func revelar(_ app:URL){
        NSWorkspace.shared.activateFileViewerSelecting([app])
    }

    private func buscar(manual:Bool) {
        guard !ui.buscando else {return}
        ui.buscando=true
        let local=dados
        Task { @MainActor in
            defer {ui.buscando=false}
            do {
                let info = try await Task.detached {try executarAtualizador(["consultar"],dados:local)}.value
                if !manual && !automatica {return}
                if info["sha"] != nil {
                    ui.oferta=info
                    ui.mostrar=livre
                } else if manual {ui.aviso="Você já está com a versão atual."}
            } catch {
                if manual {ui.aviso="Não consegui consultar o GitHub. Confira a conexão e o ambiente Python."}
            }
        }
    }

    private func preparar(_ sha:String) {
        store.preparando=true
        let local=dados
        let pasta=FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
            .appendingPathComponent("Cortes Studio/Atualizacoes")
        Task { @MainActor in
            defer {store.preparando=false}
            do {
                let info = try await Task.detached {
                    try executarAtualizador(["preparar",sha,pasta.path],dados:local)
                }.value
                guard let caminho=info["app"] else {throw CocoaError(.fileReadUnknown)}
                ui.pronta=URL(fileURLWithPath:caminho)
                ui.aviso="Clique em Mostrar no Finder, encerre o Cortes Studio e arraste a nova versão para Aplicativos. Seus cortes continuam na mesma pasta."
            } catch {
                ui.aviso="Não foi possível preparar a atualização. Confira a conexão, o espaço disponível e o Xcode. A versão instalada foi mantida."
            }
        }
    }
}
