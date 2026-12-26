import SwiftUI
import AVKit
import AppKit
import Darwin

struct PhotoRow:Decodable,Identifiable {
    let path:String, title:String, author:String, license:String, source:String
    var id:String {path}
}
private struct Answer<T:Decodable>:Decodable {
    let value:T?
    let error:String?
}
let engineRoot:URL = {
    if let path=Bundle.main.object(forInfoDictionaryKey:"CortesEnginePath") as? String {
        return URL(fileURLWithPath:path,isDirectory:true)
    }
    let local = Bundle.main.resourceURL!.appendingPathComponent("Runtime")
    if FileManager.default.isExecutableFile(atPath:local.appendingPathComponent(".venv/bin/python").path) { return local }
    return FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".local/share/cortes-studio/engine")
}()
private func callEngine<T:Decodable>(_ args:[String],_ kind:T.Type) throws -> T {
    let p=Process(), pipe=Pipe()
    let engine=engineRoot.appendingPathComponent(".venv/bin/python")
    p.executableURL=engine
    p.arguments=[Bundle.main.resourceURL!.appendingPathComponent("Motor/camadas.py").path]+args
    var env=ProcessInfo.processInfo.environment
    env["CORTES_ENGINE"]=engineRoot.path
    env["PYTHONDONTWRITEBYTECODE"]="1"
    env["PATH"]=engineRoot.appendingPathComponent(".venv/bin").path + ":/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
    env["PYTHONDONTWRITEBYTECODE"]="1"
    p.environment=env
    p.standardOutput=pipe
    p.standardError=FileHandle.nullDevice
    try p.run()
    let data=pipe.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    let answer=try? JSONDecoder().decode(Answer<T>.self,from:data)
    guard p.terminationStatus==0,let result=answer?.value else {
        throw NSError(domain:"Cortes",code:1,userInfo:[NSLocalizedDescriptionKey:answer?.error ?? "Confira a instalação do motor de vídeo e da biblioteca de imagens."])
    }
    return result
}

final class LayerState:ObservableObject {
    @Published var term=""
    @Published var images:[PhotoRow]=[]
    @Published var pick:PhotoRow?
    @Published var start=0.0
    @Published var length=2.2
    @Published var title=""
    @Published var depth=true
    @Published var height=240.0
    @Published var busy=false
    @Published var msg=""
    @Published var error=false
}
struct Camadas:View {
    @ObservedObject var s:Store
    let clip:Item
    let root:URL
    @StateObject private var ui=LayerState()
    private var phrase:String {ui.title.trimmingCharacters(in:.whitespacesAndNewlines)}
    private var remaining:Double {max(0,min(12,clip.meta.duration-ui.start))}
    private var span:Double {min(ui.length,remaining)}
    private var caption:String {clip.meta.cues.first{$0.start<=ui.start && ui.start<$0.end}?.text ?? "Pausa"}
    private let orange=Color(red:1,green:0.42,blue:0.25)
    private func run(_ mode:String){
        guard !ui.busy else{return}
        ui.busy=true;ui.error=false
        var args=[mode,root.path]
        switch mode {
        case "buscar":args.append(ui.term);ui.msg="Buscando fotos no Wikimedia Commons…"
        case "salvar":args.append(ui.pick?.path ?? "");ui.msg="Salvando a foto e os créditos…"
        case "render":
            args += [clip.video.path,String(ui.start),String(span),phrase,ui.pick?.path ?? "",ui.depth && !phrase.isEmpty ? "1":"0",String(Int(ui.height)),clip.change.copy]
            ui.msg="Criando uma cópia do vídeo com as camadas…"
        default:ui.msg="Lendo o banco de imagens…"
        }
        let command=args
        Task { @MainActor in
            defer {ui.busy=false}
            do {
                if mode=="render" {
                    let path=try await Task.detached {try callEngine(command,String.self)}.value
                    s.filter=0;s.refresh()
                    if let new=s.clips.first(where:{$0.video.path==path}) {s.select(new)}
                    s.toast("Nova edição na fila")
                    s.layers=nil
                } else {
                    let rows=try await Task.detached {try callEngine(command,[PhotoRow].self)}.value
                    if mode=="salvar" {
                        if let r=rows.first {ui.images.removeAll{$0.title==r.title};ui.images.insert(r,at:0);ui.pick=r}
                        ui.msg="Imagem salva com a fonte e a licença."
                    } else {
                        ui.images=rows;ui.pick=nil
                        ui.msg=rows.isEmpty ? (mode=="buscar" ? "Sem resultados CC0 ou de domínio público. Tente palavras em inglês." : "Busque uma imagem ou use só o lettering.") : "Selecione uma foto para inserir no trecho."
                    }
                }
            } catch let failure {ui.error=true;ui.msg=failure.localizedDescription}
        }
    }
    var galeria:some View {
        VStack(alignment:.leading,spacing:9){
            HStack {
                Text("B-roll").font(.headline)
                Spacer()
                Button("Salvas"){run("listar")}
                Button {s.open(root.appendingPathComponent("Banco de imagens"))} label:{Image(systemName:"folder")}
            }
            HStack {
                TextField("Ex. notebook pen",text:$ui.term).onSubmit{if !ui.term.isEmpty {run("buscar")}}
                Button("Buscar"){run("buscar")}.disabled(ui.term.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty)
            }
            ScrollView(.horizontal,showsIndicators:true){
                HStack(spacing:8) {
                    ForEach(ui.images){row in
                        if let img=NSImage(contentsOfFile:row.path) {
                            Button {ui.pick=ui.pick?.id==row.id ? nil:row} label:{
                                Image(nsImage:img).resizable().scaledToFill().frame(width:95,height:82).clipped()
                                    .clipShape(RoundedRectangle(cornerRadius:7))
                                    .overlay(RoundedRectangle(cornerRadius:7).stroke(ui.pick?.id==row.id ? orange:Color.clear,lineWidth:3))
                            }.buttonStyle(.plain).help(row.title)
                        }
                    }
                }.padding(3)
            }.frame(height:98)
            HStack {
                if let row=ui.pick {
                    if let url=URL(string:row.source),url.host=="commons.wikimedia.org" {
                        Link(row.author+" · "+row.license,destination:url).lineLimit(1).help(row.title)
                    }
                    Spacer()
                    Button("Salvar foto"){run("salvar")}.disabled(!row.path.contains("/.busca/"))
                    Button("Remover"){ui.pick=nil}.help("Tirar da montagem e manter o arquivo")
                } else {
                    Text("Wikimedia Commons   ·   CC0 e domínio público").foregroundStyle(.secondary)
                }
            }.font(.caption).frame(height:24)
        }
    }
    var lettering:some View {
        VStack(alignment:.leading,spacing:10){
            Text("Lettering animado").font(.headline)
            HStack{
                TextField("Palavra ou frase curta",text:$ui.title)
                Text("\(phrase.count)/24").monospacedDigit().foregroundStyle(phrase.count>24 ? .red:.secondary)
            }
            HStack{
                Toggle("Atrás da pessoa",isOn:$ui.depth).disabled(ui.pick != nil || phrase.isEmpty)
                Spacer()
                Text("Altura").foregroundStyle(.secondary)
                Slider(value:$ui.height,in:120...950,step:5).frame(width:117).disabled(phrase.isEmpty)
            }
            Text(ui.pick != nil ? "O B-roll cobre a cena. Para usar a máscara, remova a foto deste trecho." : "A máscara acompanha a pessoa. A legenda continua na frente.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
        }.onChange(of:ui.pick?.id){_,id in if id != nil {ui.depth=false}}
    }
    var body:some View {
        VStack(alignment:.leading,spacing:16){
            HStack{
                Text("Camadas").font(.system(size:23,weight:.bold))
                Text(clip.meta.title).foregroundStyle(.secondary).lineLimit(1)
                Spacer()
                Button("Fechar"){s.layers=nil}.keyboardShortcut(.cancelAction).disabled(ui.busy)
            }
            HStack(alignment:.top,spacing:24){
                VStack(alignment:.leading,spacing:9){
                    PlayerSurface(player:s.player).frame(width:208,height:370).clipShape(RoundedRectangle(cornerRadius:12))
                    Text("Original   ·   "+caption).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                    HStack{
                        Button {s.play()}label:{Image(systemName:s.isPlaying ? "pause.fill":"play.fill")}
                        Button("Usar este instante"){s.player.pause();ui.start=min(s.played,max(0,clip.meta.duration-0.4))}
                    }
                }.frame(width:208)
                VStack(alignment:.leading,spacing:13){
                    galeria
                    Divider()
                    lettering
                    Divider()
                    HStack{ Text("Início").frame(width:52,alignment:.leading)
                        Slider(value:$ui.start,in:0...max(0.01,clip.meta.duration-0.4),step:0.1).onChange(of:ui.start){_,v in s.player.pause();s.seek(v)}
                        Text(String(format:"%.1f s",ui.start)).monospacedDigit().frame(width:61)
                    }
                    HStack{ Text("Duração").frame(width:52,alignment:.leading)
                        Slider(value:$ui.length,in:0.3...max(0.4,min(12,clip.meta.duration)),step:0.1)
                        Text(String(format:"%.1f s",span)).monospacedDigit().frame(width:61)
                    }
                }.frame(width:438)
            }.disabled(ui.busy)
            Divider()
            HStack{
                if ui.busy {ProgressView().controlSize(.small)}
                Text(ui.msg).font(.caption).foregroundStyle(ui.error ? Color.red:Color.secondary).lineLimit(3)
                Spacer()
                Button("Criar nova versão"){s.player.pause();run("render")}.buttonStyle(.borderedProminent)
                    .disabled(ui.busy || phrase.count>24 || (ui.pick==nil && phrase.isEmpty) || span<0.3)
            }
        }.padding(24).frame(width:720).background(Color(white:0.095)).tint(orange).preferredColorScheme(.dark)
        .onAppear{ui.start=min(max(0,s.played),max(0,clip.meta.duration-0.4));run("listar")}
        .onDisappear{s.player.pause()}.interactiveDismissDisabled(ui.busy)
    }
}

// O bloqueio por usuário também cobre duas cópias iniciadas ao mesmo tempo.
@MainActor enum SingleStudio {
    static var lock:Int32 = -1
    static func enter() {
        let id=Bundle.main.bundleIdentifier ?? "com.balbinramex.cortesstudio"
        let pid=ProcessInfo.processInfo.processIdentifier
        let file=FileManager.default.temporaryDirectory.appendingPathComponent(id+".lock")
        lock=Darwin.open(file.path,O_RDWR | O_CREAT | O_NOFOLLOW,0o600)
        let occupied=lock >= 0 && flock(lock,LOCK_EX | LOCK_NB) != 0
        let previous=NSRunningApplication.runningApplications(withBundleIdentifier:id).filter{!$0.isTerminated && $0.processIdentifier != pid}
        if occupied || previous.contains(where:{$0.isFinishedLaunching}) {
            if let target=previous.first(where:{$0.isFinishedLaunching}) ?? previous.first {
                target.activate(options:[.activateAllWindows])
                if target.bundleURL != Bundle.main.bundleURL {
                    let alert=NSAlert()
                    alert.messageText="O Cortes Studio já está aberto"
                    alert.informativeText="Finalize a captura e encerre a outra versão antes de abrir esta."
                    alert.runModal()
                }
            }
            exit(0)
        }
    }
}
