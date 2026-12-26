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
    @Published var oferta:[String:String]?
    @Published var mostrar = false
    @Published var aviso = ""
}

struct MenuAtualizacao: View {
    @ObservedObject var store:Store
    let dados:URL
    @AppStorage("buscarAtualizacoes") private var automatica = true
    @AppStorage("ultimaOfertaPublica") private var avisada = ""
    @StateObject private var ui=EstadoAtualizacao()
    private var livre:Bool { !store.active && !store.tutorial && store.layers == nil }
    var body:some View {
        Menu {
            Button("Verificar atualizações…"){ buscar(manual:true) }
                .disabled(ui.buscando || !livre)
            Toggle("Avisos automáticos",isOn:$automatica)
        } label: {
            Label(store.preparando ? "Preparando…" : ui.buscando ? "Consultando…" : "Atualizações",systemImage:"arrow.triangle.2.circlepath")
        }.fixedSize().disabled(store.preparando)
        .onReceive(Timer.publish(every:900,on:.main,in:.common).autoconnect()){ _ in
            if automatica && livre && ui.oferta == nil { buscar(manual:false) }
        }
        .onChange(of:livre,initial:true){_,pode in
            if pode && !ui.consultou {
                ui.consultou=true
                if automatica {buscar(manual:false)}
            }
            if pode && ui.oferta != nil {ui.mostrar=true}
        }
        .alert("Atualização lançada",isPresented:$ui.mostrar,presenting:ui.oferta){ info in
            Button("Agora não",role:.cancel){avisada=info["versao"] ?? "";ui.oferta=nil}
            Button("Baixar instalador"){
                ui.oferta=nil
                if let destino=info["url"],let url=URL(string:destino),NSWorkspace.shared.open(url){
                    avisada=info["versao"] ?? ""
                } else {ui.aviso="Não foi possível abrir o navegador."}
            }
        } message:{ info in
            Text(verbatim:"Cortes Studio "+(info["versao"] ?? "")+" disponível.\n\n"+(info["resumo"] ?? "")+"\n\nFeche o app antes de substituir a versão em Aplicativos.")
        }
        .alert("Atualizações",isPresented:Binding(get:{!ui.aviso.isEmpty},set:{if !$0 {ui.aviso=""}})){
            Button("OK",role:.cancel){}
        } message:{ Text(ui.aviso) }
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
                if let versao=info["versao"] {
                    if !manual && avisada==versao {return}
                    ui.oferta=info
                    ui.mostrar=livre
                } else if manual {ui.aviso="Você já está com a versão atual."}
            } catch {
                if manual {ui.aviso="Não consegui consultar o GitHub. Confira a conexão e o ambiente Python."}
            }
        }
    }

}
