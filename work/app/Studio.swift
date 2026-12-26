import Combine
import SwiftUI
import AppKit
import AVKit
import UniformTypeIdentifiers

private let accent=Color(red:1,green:0.60,blue:0.36)
private let mint=Color(red:0.38,green:0.85,blue:0.66)
private let panel=Color(red:0.105,green:0.121,blue:0.164)
private let base=Color(red:0.051,green:0.063,blue:0.094)
private let muted=Color(red:0.68,green:0.70,blue:0.74)
private let hairlineColor=Color.white.opacity(0.095)
private let stages=["Revisão","Aprovados","Arquivo"]
private let fm=FileManager.default
private let workspace:URL = {
    let docs=fm.homeDirectoryForCurrentUser.appendingPathComponent("Documents")
    if let path=Bundle.main.object(forInfoDictionaryKey:"CortesDataPath") as? String {
        return URL(fileURLWithPath:path,isDirectory:true)
    }
    return docs.appendingPathComponent("Cortes Studio")
}()
private let res=Bundle.main.resourceURL!
private let tool=res.appendingPathComponent("Motor")
private let lib=Library(root:workspace)
private let bundledModel=engineRoot.appendingPathComponent("assets/models/rapido.bin")
private let installed=fm.fileExists(atPath:bundledModel.path) ? bundledModel : workspace.appendingPathComponent("work/CortesLive/rapido.bin")
private let agy=[fm.homeDirectoryForCurrentUser.appendingPathComponent(".local/bin/agy").path,"/opt/homebrew/bin/agy","/usr/local/bin/agy"].contains{fm.isExecutableFile(atPath:$0)}
private let profiles:[URL] = {
    let folder=workspace.appendingPathComponent("Referencias")
    return ((try? fm.contentsOfDirectory(at:folder,includingPropertiesForKeys:[.isDirectoryKey],options:.skipsHiddenFiles)) ?? [])
        .filter { (try? $0.resourceValues(forKeys:[.isDirectoryKey]).isDirectory) == true }
        .sorted { $0.lastPathComponent < $1.lastPathComponent }
}()
@MainActor final class Store: ObservableObject {
    func abrirPainel() {
        let p=Process()
        p.executableURL=engineRoot.appendingPathComponent(".venv/bin/python")
        p.arguments=["-B",tool.appendingPathComponent("painel.py").path,workspace.path]
        var env=ProcessInfo.processInfo.environment
        env["PYTHONDONTWRITEBYTECODE"]="1"
    env["PATH"]=engineRoot.appendingPathComponent(".venv/bin").path + ":/opt/homebrew/bin:/usr/local/bin:"+fm.homeDirectoryForCurrentUser.path+"/.local/bin:/usr/bin:/bin"
        env["CORTES_ENGINE"]=engineRoot.path
        env["YUNET"]=engineRoot.appendingPathComponent("assets/models/face_detection_yunet_2023mar.onnx").path
        env["MODELO_CORTES"]=installed.path
        p.environment=env
        p.currentDirectoryURL=workspace
        do {try fm.createDirectory(at:workspace,withIntermediateDirectories:true); try p.run()}
        catch {status="Não consegui iniciar o painel. Verifique o ambiente Python."}
    }
    @Published var postAberto=false
    @Published var palavras = ""
    @Published var tutorial = !UserDefaults.standard.bool(forKey:"tutorial080")
    @Published var options=false
    @Published var showStyle=false
    @Published var visual=Aparencia()
    @Published var groupFocus=true
    @Published var zoom=100
    @Published var layers:Item?
    @Published var showLog=false
    @Published var details=false
    @Published var approveExternal=false
    @Published var clips:[Item]=[]
    @Published var filter=0
    @Published var selected=""
    @Published var link=""
    @Published var extras:[String]=[]
    @Published var photos:[URL]=[]
    @Published var person=""
    @Published var picking=false
    @Published var onlyPerson = false
    @Published var rewind=true
    @Published var minutes=2
    @Published var pandaInicio=0
    @Published var pandaDuracao=0
    var isPanda:Bool { URL(string:link.trimmingCharacters(in:.whitespacesAndNewlines))?.host?.lowercased().hasSuffix(".tv.pandavideo.com.br") == true }
    @Published var history=false
    @Published var confirmVoice=false
    var personName:String {person.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty ? "Referência" : person.trimmingCharacters(in:.whitespacesAndNewlines)}
    var isLocal:Bool {link.hasPrefix("/")}
    var isReplay:Bool {rewind && !isLocal && ["youtube.com","youtu.be","www.youtube.com","m.youtube.com"].contains(URL(string:link)?.host?.lowercased() ?? "")}
    var actionName:String {isPanda ? "Gerar cortes" : isLocal ? "Gerar cortes" : isReplay ? "Buscar do início":"Iniciar captura"}
    var sources:[String] {isLocal ? [link]+extras : []}
    func choosePhotos(){
        let p=NSOpenPanel()
        p.title="Use de uma a oito fotos da mesma pessoa"
        p.allowsMultipleSelection=true
        p.allowedContentTypes=[.jpeg,.png,.webP]
        if p.runModal() == .OK {
            photos=Array(p.urls.prefix(8));person="";onlyPerson=true
            select(list.first)
        }
    }
    @Published var editor="local"
    @Published var shorten=false
    @Published var tracking=true
    @Published var preparando=false
    @Published var active=false
    @Published var stopping=false
    @Published var issue=false
    @Published var status="Pronto para capturar"
    @Published var note=""
    @Published var logs:[String]=[]
    @Published var tab=0
    @Published var played:Double=0
    @Published var isPlaying=false
    @Published var sorted=false
    var process:Process?
    var player=AVPlayer()
    var observer:Any?
    var buffer=""
    var stamp=Date()
    var initial=0
    var runningFile=false
    var list:[Item] {
        let arr=clips.filter{$0.stage==filter && (!onlyPerson || photos.isEmpty || $0.meta.source.hasPrefix(personName+" •"))}
        return sorted ? arr.sorted{$0.score>$1.score}:arr
    }
    var item:Item? { clips.first{$0.id==selected} }
    init(){
        try? fm.createDirectory(at:lib.sessions,withIntermediateDirectories:true)
        refresh()
        observer=player.addPeriodicTimeObserver(forInterval:CMTime(seconds:0.18,preferredTimescale:600), queue:.main){[weak self] t in
            Task { @MainActor in
                guard let self=self else{return}
                let playing=self.player.timeControlStatus == .playing
                if self.isPlaying != playing {self.isPlaying=playing}
                if t.seconds.isFinite && abs(t.seconds-self.played)>0.04 { self.played=t.seconds }
            }
        }
    }
    @Published var libraryError=""
    func refresh(force:Bool=false){
        do {
            _ = try fm.contentsOfDirectory(atPath:lib.sessions.path)
        } catch {
            if libraryError.isEmpty { libraryError="Não foi possível ler Meus Cortes. Confira o acesso a Documentos em Privacidade e Segurança." }
            return
        }
        if !libraryError.isEmpty { libraryError="" }
        let updated=lib.all(force ? [] : clips)
        if force || clips.map({$0.id}) != updated.map({$0.id}) {
            let old=clips.count
            clips=updated
            if active && updated.count>old {toast("Novo corte na fila")}
        }
        if !list.contains(where:{$0.id==selected}) {select(list.first)}
    }
    func reloadQueue() {
        refresh(force:true)
        if !libraryError.isEmpty { return }
        if filter != 0 { filter=0 }
        if list.isEmpty && clips.contains(where:{$0.stage==0}) { onlyPerson=false }
        if !list.contains(where:{$0.id==selected}) {select(list.first)}
        toast("Fila atualizada · "+String(list.count)+" cortes")
    }
    func select(_ x:Item?){
        player.pause();isPlaying=false;played=0
        selected=x?.id ?? ""
        player.replaceCurrentItem(with:x.map{ AVPlayerItem(url:$0.video) })
        tab=0
    }
    func seek(_ d:Double){ played=d;player.seek(to:CMTime(seconds:d,preferredTimescale:600),toleranceBefore:.zero,toleranceAfter:.zero) }
    func play(){
        if player.timeControlStatus == .playing {player.pause()}
        else {
            if played >= (item?.meta.duration ?? 0)-0.25 {seek(0)}
            player.play()
        }
    }
    func toast(_ message:String) {
        note=message
        DispatchQueue.main.asyncAfter(deadline:.now()+3) {[weak self] in if self?.note==message { self?.note="" }}
    }
    func modify(_ change: (inout Change)->Void) {
        guard let idx=clips.firstIndex(where:{$0.id==selected}) else{return}
        var x=clips[idx];change(&x.change)
        do {try lib.persist(x); clips[idx]=x}
        catch {issue=true;status="Falha ao salvar a revisão. Confira o espaço e as permissões."}
    }
    func move(_ target:Int){
        modify{$0.stage=target}
        guard item?.stage==target else {return}
        toast(["Corte de volta à fila","MP4 e texto salvos em Aprovados","Corte arquivado"][target])
        select(list.first)
    }
    func open(_ dir:URL){try? fm.createDirectory(at:dir,withIntermediateDirectories:true);NSWorkspace.shared.open(dir)}
    func chooseFile(){
        let p=NSOpenPanel()
        p.allowsMultipleSelection=true
        p.allowedContentTypes=[.movie,.video,.mpeg4Movie,.quickTimeMovie]
        if p.runModal() == .OK,let u=p.urls.first {link=u.path;extras=p.urls.dropFirst().map{$0.path}}
    }
    func receive(_ s:String){
        buffer+=s
        while let newline=buffer.firstIndex(of:"\n") {
            let line=String(buffer[..<newline]).trimmingCharacters(in:.whitespacesAndNewlines)
            buffer.removeSubrange(...newline)
            if line.isEmpty || line.contains("[ WARN:") || line.contains("http") || line.count>260 {continue}
            if logs.count>=80 {logs.removeFirst()}
            logs.append(line)
            if stopping {continue}
            var clean=line.replacingOccurrences(of:"^[0-9.]+ s ",with:"",options:.regularExpression)
            if clean.hasPrefix("Bloco fechado") {clean="Recebendo vídeo  ·  "+timeText(Double(clean.split(separator:" ").last ?? "0") ?? 0)}
            if clean.contains("Falha de rede"){clean="Sem conexão com a plataforma"}
            if clean.contains("Iniciando captura"){clean=runningFile ? "Lendo a gravação":"Abrindo transmissão"}
            if clean.contains("Para revisar"){clean="Novo corte disponível";refresh()}
            if clean.contains("Transcrito até"){clean="Analisando as falas"}
            status=clean
        }
    }
    func start(){
        if active {return}
        let input=link.trimmingCharacters(in:.whitespacesAndNewlines)
        issue=true
        if !fm.fileExists(atPath:installed.path) {status="Modelo de voz não encontrado no projeto."; return}
        runningFile=input.hasPrefix("/") && fm.fileExists(atPath:input)
        if !runningFile {
            guard let url=URL(string:input),url.scheme=="https",url.host != nil, url.user==nil, url.password==nil else {status="Cole um link HTTPS ou escolha um vídeo no Mac.";return}
        }
        if editor=="agy" && !agy {status="O comando agy ainda não está instalado.";return}
        let proc=Process()
        proc.executableURL=URL(fileURLWithPath:"/bin/bash")
        let label=runningFile ? URL(fileURLWithPath:input).deletingPathExtension().lastPathComponent : (input.contains("youtu") ? "YouTube • "+(URL(string:input)?.lastPathComponent ?? "Live") : "Transmissão")
        var args=[tool.appendingPathComponent("Iniciar.command").path,input,"--rotulo",label,"--saida",lib.sessions.path,"--editor",editor]
        if let font=visual.fonte, !fm.isReadableFile(atPath:font.path) {
            status="Fonte indisponível. Abra Estilo para substituir ou remover.";return
        }
        args+=visual.argumentos
        let termos=palavras.trimmingCharacters(in:.whitespacesAndNewlines)
        if !termos.isEmpty {args.append("--palavras="+termos)}
        if !photos.isEmpty {
            if groupFocus {args+=["--grupo","--zoom",String(zoom)]}
            guard photos.allSatisfy({fm.isReadableFile(atPath:$0.path)}) else {status="Foto indisponível. Escolha novamente a referência.";return}
            for photo in photos {args+=["--foto",photo.path]}
            args+=["--pessoa",personName]
        }
        if runningFile {for file in extras {args+=["--mais",file]}}
        else if isPanda {args+=["--panda-inicio",String(pandaInicio),"--panda-minutos",String(pandaDuracao)]}
        else if isReplay {args+=["--reprise",String(minutes)]}
        if shorten {args.append("--encurtar")}
        proc.arguments=args
        var env=ProcessInfo.processInfo.environment
        env["PYTHONDONTWRITEBYTECODE"]="1"
        env["CORTES_ENGINE"]=engineRoot.path
        env["MODELO_CORTES"]=installed.path
        env["EDITOR_APPLE"]=Bundle.main.bundleURL.appendingPathComponent("Contents/MacOS/Editor").path
        env["CORTES_FOCO"]=tracking ? "1":"0"
        proc.environment=env
        proc.currentDirectoryURL=tool
        proc.standardInput=FileHandle.nullDevice
        let pipe=Pipe()
        proc.standardOutput=pipe;proc.standardError=pipe
        let readEnd=pipe.fileHandleForReading
        readEnd.readabilityHandler={ [weak self] handle in
            let data=handle.availableData
            if data.isEmpty {handle.readabilityHandler=nil;return}
            let s=String(decoding:data,as:UTF8.self)
            DispatchQueue.main.async { [weak self] in self?.receive(s) }
        }
        proc.terminationHandler={ [weak self] p in
            DispatchQueue.main.asyncAfter(deadline:.now()+0.2){ [weak self] in
                guard let self=self else{return}
                readEnd.readabilityHandler=nil
                self.active=false;self.refresh()
                let count=max(0,self.clips.count-self.initial)
                self.issue=p.terminationStatus != 0 && !self.stopping
                if self.issue {
                    let reason=self.logs.last ?? ""
                    self.status=self.logs.contains(where:{$0.contains("Falha de rede")}) ? "Sem acesso à plataforma. Verifique a rede ou abra uma gravação." : (reason.isEmpty || reason.contains("Error") ? "Não foi possível processar a fonte. Consulte o registro.":String(reason.prefix(90)))
                } else if count==0 && !termos.isEmpty && !self.stopping {
                    self.status="Nenhum trecho com essas palavras e filtros."
                } else {self.status=(self.stopping ? "Interrompido":"Concluído")+"  ·  "+String(count)+(count==1 ? " novo corte":" novos cortes")}
                self.stopping=false; self.process=nil
            }
        }
        do {
            logs=[];buffer="";initial=clips.count;filter=0;refresh()
            try proc.run();process=proc;issue=false;active=true;stamp=Date()
            status=runningFile ? "Preparando a gravação":"Consultando a transmissão"
        } catch {readEnd.readabilityHandler=nil;status="Não consegui abrir o motor de captura."}
    }
    func stop(){guard let p=process,p.isRunning else{return};stopping=true;status="Finalizando os cortes em andamento";p.terminate()}
}
struct PlayerSurface:NSViewRepresentable {
    let player:AVPlayer
    func makeNSView(context:Context)->AVPlayerView {
        let v=AVPlayerView()
        v.controlsStyle = .none
        v.player=player;v.videoGravity = .resizeAspect
        return v
    }
    func updateNSView(_ v:AVPlayerView,context:Context){if v.player !== player {v.player=player}}
}
struct Pill:ButtonStyle {
    var fill:Color=Color.white.opacity(0.08)
    var ink:Color = .white
    var height:CGFloat=36
    func makeBody(configuration:Configuration)->some View {
        configuration.label.font(.system(size:13,weight:.semibold)).foregroundStyle(ink)
            .padding(.horizontal,14).frame(height:height)
            .background(fill.opacity(configuration.isPressed ? 0.68:1),in:RoundedRectangle(cornerRadius:9))
            .contentShape(Rectangle())
    }
}
struct Caption:View {
    let str:String
    init(_ str:String){self.str=str}
    var body:some View {Text(str.uppercased()).font(.system(size:10,weight:.bold)).tracking(1.2).foregroundStyle(muted)}
}
struct Card:View {
    let x:Item
    var highlighted:Bool
    var body:some View {
        HStack(spacing:12) {
            ZStack(alignment:.bottomTrailing) {
                if let pic=NSImage(contentsOf:x.file("jpg")){
                    Image(nsImage:pic).resizable().scaledToFill().frame(width:64,height:96).clipped()
                } else {Color.black.frame(width:64,height:96)}
                Text(timeText(x.meta.duration)).monospacedDigit().font(.system(size:10,weight:.bold)).padding(4).background(.black.opacity(0.75),in:RoundedRectangle(cornerRadius:5)).padding(4)
            }.clipShape(RoundedRectangle(cornerRadius:7))
            VStack(alignment:.leading,spacing:7){
                HStack(spacing:4) {
                    if x.meta.demo {Text("TESTE").font(.system(size:9,weight:.bold)).foregroundStyle(accent)}
                    Text(x.meta.source).font(.system(size:11,weight:.medium)).foregroundStyle(muted).lineLimit(1)
                }
                Text(x.meta.title).font(.system(size:13,weight:.semibold)).lineLimit(3).multilineTextAlignment(.leading).fixedSize(horizontal:false,vertical:true)
                HStack(spacing:5){
                    Image(systemName:"chart.bar.fill").foregroundStyle(mint)
                    Text("\(x.score)/100").fontWeight(.semibold)
                    Spacer()
                    Text(timeText(x.meta.offset)).monospacedDigit().foregroundStyle(muted)
                }.font(.caption)
            }.frame(maxWidth:.infinity,alignment:.leading)
        }.padding(10).background(highlighted ? accent.opacity(0.10):panel,in:RoundedRectangle(cornerRadius:16))
        .overlay(RoundedRectangle(cornerRadius:16).stroke(highlighted ? accent.opacity(0.8):hairlineColor))
    }
}
private struct PropostaPost:Decodable, Sendable {
    let reels:String
    let shorts:String
    let motivo:String

    static func ler(_ arquivo:URL) throws -> PropostaPost {
        let p=Process(), saida=Pipe()
        p.executableURL=engineRoot.appendingPathComponent(".venv/bin/python")
        p.arguments=["-B",tool.appendingPathComponent("redacao.py").path,arquivo.path]
        p.standardOutput=saida
        p.standardError=FileHandle.nullDevice
        try p.run()
        let dados=saida.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        guard p.terminationStatus==0 else {throw CocoaError(.fileReadUnknown)}
        return try JSONDecoder().decode(PropostaPost.self,from:dados)
    }
}

private final class EstadoPost:ObservableObject {
    @Published var shorts=false
    @Published var proposta:PropostaPost?
    @Published var erro=false
}

private struct SugestaoPost:View {
    @ObservedObject var s:Store
    let corte:Item
    @StateObject private var ui=EstadoPost()
    func fechar() {s.postAberto=false}
    var body:some View {
        VStack(alignment:.leading,spacing:14) {
            HStack {
                Text("Legenda da publicação").font(.headline)
                Spacer()
                Button("Fechar"){fechar()}
            }
            Picker("Formato",selection:$ui.shorts) {
                Text("Reels").tag(false)
                Text("Shorts").tag(true)
            }.labelsHidden().pickerStyle(.segmented)
            if let p=ui.proposta {
                let legenda=ui.shorts ? p.shorts:p.reels
                Text(ui.shorts ? "Use a primeira linha como título do Short.":p.motivo)
                    .foregroundStyle(.secondary).font(.callout).fixedSize(horizontal:false,vertical:true)
                ScrollView {
                    Text(legenda).textSelection(.enabled).lineSpacing(4)
                        .frame(maxWidth:.infinity,alignment:.leading).padding(14)
                }.frame(height:195).background(panel,in:RoundedRectangle(cornerRadius:10))
                HStack {
                    Button("Copiar sugestão"){
                        NSPasteboard.general.clearContents()
                        NSPasteboard.general.setString(legenda,forType:.string)
                        s.toast("Sugestão copiada")
                        fechar()
                    }
                    Spacer()
                    Button("Usar no post"){
                        guard s.selected==corte.id else {return}
                        s.modify{$0.copy=legenda}
                        fechar()
                    }.buttonStyle(.borderedProminent).disabled(s.selected != corte.id)
                }
                Text("Usar no post substitui o texto salvo deste corte.").font(.caption).foregroundStyle(.secondary)
            } else if ui.erro {
                Text("Não consegui criar a legenda. Confira a transcrição e o ambiente Python.")
                    .fixedSize(horizontal:false,vertical:true)
            } else {
                ProgressView("Lendo a fala…")
            }
        }.padding(18).frame(width:380).preferredColorScheme(.dark).tint(accent)
        .task {
            let url=corte.file("meta.json")
            do { ui.proposta=try await Task.detached {try PropostaPost.ler(url)}.value }
            catch { ui.erro=true }
        }
    }
}

struct Screen:View {
    @ObservedObject var s:Store
    let clock=Timer.publish(every:2,on:.main,in:.common).autoconnect()
    var top:some View {
        VStack(spacing:14){
            HStack(spacing:10) {
                Image(nsImage:NSApplication.shared.applicationIconImage).resizable().scaledToFit().frame(width:38,height:38).accessibilityHidden(true)
                Text("Cortes Studio 0.9.13").font(.system(size:20,weight:.bold,design:.rounded)).tracking(-0.6)
                Rectangle().fill(hairlineColor).frame(width:1,height:20).padding(.horizontal,9)
                Circle().fill(s.issue ? .yellow : s.active ? mint:muted).frame(width:7,height:7)
                Text(s.status).font(.system(size:12,weight:.medium)).foregroundStyle(s.issue ? .yellow:muted).lineLimit(1).help(s.status)
                if s.active { Text(s.stamp,style:.timer).monospacedDigit().font(.caption).foregroundStyle(mint).frame(width:66) }
                Spacer()
                if !s.note.isEmpty {Text(s.note).foregroundStyle(mint).font(.caption).lineLimit(1)}
                Button{s.abrirPainel()}label:{Label("Painel",systemImage:"slider.horizontal.3")}.buttonStyle(Pill(height:32))
                MenuAtualizacao(store:s,dados:workspace)
                Button{s.tutorial=true}label:{Label("Tutorial",systemImage:"questionmark.circle")}.buttonStyle(Pill(height:32))
                Button{s.showLog.toggle()}label:{Image(systemName:"list.bullet.rectangle")}.buttonStyle(.plain).help("Registro da captura")
                    .popover(isPresented:$s.showLog){VStack(alignment:.leading,spacing:16){
                        Text("Atividade").font(.headline)
                        ScrollView {Text(s.logs.isEmpty ? "Nenhuma captura nesta sessão.":s.logs.reversed().joined(separator:"\n")).font(.system(.caption,design:.monospaced)).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading)}
                    }.padding().frame(width:470,height:310)}
                Button{ s.open(lib.approved) } label:{ Label("Aprovados",systemImage:"folder") }.buttonStyle(Pill(height:32))
            }
            HStack(spacing:9) {
                HStack(spacing:10){
                    Image(systemName:s.link.hasPrefix("/") ? "film":"link").foregroundStyle(muted)
                    if !s.extras.isEmpty {
                        Button("\(s.sources.count) gravações selecionadas"){s.history.toggle()}.buttonStyle(.plain).font(.system(size:14,weight:.medium)).popover(isPresented:$s.history){originals}
                        Spacer()
                    } else {
                        TextField("Cole um link do YouTube ou Panda Video",text:$s.link).textFieldStyle(.plain).font(.system(size:14)).onSubmit{begin()}.disabled(s.active)
                    }
                    if !s.link.isEmpty && !s.active {Button{s.link="";s.extras=[]}label:{Image(systemName:"xmark.circle.fill").foregroundStyle(muted)}.buttonStyle(.plain)}
                }.padding(.horizontal,14).frame(height:42).background(.black.opacity(0.28),in:RoundedRectangle(cornerRadius:10)).overlay(RoundedRectangle(cornerRadius:10).stroke(hairlineColor))
                Button{s.picking.toggle()}label:{
                    HStack(spacing:7){
                        if let u=s.photos.first,let im=NSImage(contentsOf:u){ Image(nsImage:im).resizable().scaledToFill().frame(width:25,height:25).clipShape(Circle()) }
                        else {Image(systemName:"person.crop.circle")}
                        Text(s.photos.isEmpty ? "Pessoa":s.personName).lineLimit(1).frame(maxWidth:112)
                    }
                }.buttonStyle(Pill(fill:s.photos.isEmpty ? .white.opacity(0.08):mint.opacity(0.13),ink:s.photos.isEmpty ? .white:mint,height:42)).disabled(s.active).popover(isPresented:$s.picking){referencePanel}
                Button{s.showStyle.toggle()}label:{Label("Estilo",systemImage:"textformat")}
                    .buttonStyle(Pill(height:42)).disabled(s.active).popover(isPresented:$s.showStyle){PainelEstilo(estilo:$s.visual)}
                Button{s.chooseFile()}label:{Label("Vídeos",systemImage:"folder")}.buttonStyle(Pill(height:42)).disabled(s.active)
                Button{s.options.toggle()}label:{Image(systemName:"slider.horizontal.3")}.buttonStyle(Pill(height:42)).help("Opções de captura").popover(isPresented:$s.options){settings}
                if s.active {
                    Button{s.stop()}label:{Label(s.stopping ? "Finalizando":"Parar captura",systemImage:"stop.fill")}.buttonStyle(Pill(fill:.red.opacity(0.22),height:42)).disabled(s.stopping)
                } else {
                    Button{begin()}label:{Label(s.actionName,systemImage:s.isLocal ? "scissors":s.isReplay ? "backward.end.fill":"dot.radiowaves.left.and.right")}.buttonStyle(Pill(fill:accent,ink:.black,height:42)).disabled(s.preparando)
                }
            }
            HStack(spacing:10){
                Label("Palavras-chave",systemImage:"text.magnifyingglass").foregroundStyle(accent)
                TextField("Opcional. Exemplo: liderança, ponto de virada",text:$s.palavras)
                    .textFieldStyle(.plain).disabled(s.active).onSubmit{begin()}
                if !s.palavras.isEmpty && !s.active {
                    Button{s.palavras=""}label:{Image(systemName:"xmark.circle.fill")}.buttonStyle(.plain).help("Voltar à seleção automática")
                }
                Text("Separe por vírgulas  ·  12 s antes e 20 s depois").font(.caption).foregroundStyle(muted)
            }.font(.system(size:13)).padding(.horizontal,14).frame(height:34)
                .background(.black.opacity(0.28),in:RoundedRectangle(cornerRadius:9))
                .help("Preencha para gerar só os trechos em que uma das expressões for reconhecida.")
        }.padding(.horizontal,22).padding(.vertical,12)
    }
    func begin(){
        if s.active || s.preparando {return}
        if s.editor=="agy" {s.approveExternal=true} else {s.start()}
    }
    var originals:some View {
        VStack(alignment:.leading,spacing:14){
            Text("Originais").font(.headline)
            ScrollView{
                ForEach(s.sources,id:\.self){path in
                    Button{NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath:path)])}label:{
                        Label(URL(fileURLWithPath:path).lastPathComponent,systemImage:"film").lineLimit(1)
                    }.buttonStyle(.plain).padding(6).frame(maxWidth:.infinity,alignment:.leading)
                }
            }.frame(height:210)
        }.padding(18).frame(width:325)
    }
    var referencePanel:some View {
        VStack(alignment:.leading,spacing:14){
            Text("Pessoa em destaque").font(.headline)
            if !s.photos.isEmpty {
                ScrollView(.horizontal,showsIndicators:false) {
                    HStack(spacing:6) {
                        ForEach(s.photos,id:\.self){u in
                            if let img=NSImage(contentsOf:u){
                                Image(nsImage:img).resizable().scaledToFill().frame(width:56,height:72).clipShape(RoundedRectangle(cornerRadius:7))
                            }
                        }
                    }
                }
                TextField("Nome para a fila",text:$s.person).textFieldStyle(.roundedBorder)
                Toggle("Focar mesmo com outras pessoas",isOn:$s.groupFocus)
                if s.groupFocus {
                    Stepper("Zoom no rosto   \(s.zoom)%",value:$s.zoom,in:100...160,step:10)
                }
                Text(s.groupFocus ? "Em vídeos já verticais, aumente o zoom para dar espaço ao recorte. Cenas ambíguas podem ficar de fora." : "Prioriza planos individuais com enquadramento fixo.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                Divider()
                Toggle("Mostrar só essa pessoa na fila",isOn:$s.onlyPerson)
                Text("Para gerar sem filtro visual, remova as fotos.").font(.caption).foregroundStyle(.secondary)
            }
            Text("Use até 8 fotos nítidas da mesma pessoa, de frente e de perfil. O filtro busca semelhança e movimento. Confira a voz antes de aprovar.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
            Button("Escolher fotos…"){s.choosePhotos()}
            if !profiles.isEmpty {
                Menu("Perfis locais") {
                    ForEach(profiles,id:\.self){folder in
                        Button(folder.lastPathComponent) {
                            let files=((try? fm.contentsOfDirectory(at:folder,includingPropertiesForKeys:nil,options:.skipsHiddenFiles)) ?? [])
                                .filter{["jpg","jpeg","png","webp"].contains($0.pathExtension.lowercased())}.sorted{$0.path<$1.path}
                            guard !files.isEmpty else {s.toast("Nenhuma foto encontrada");return}
                            s.person=folder.lastPathComponent
                            s.photos=Array(files.prefix(8));s.onlyPerson=true;s.select(s.list.first)
                        }
                    }
                }
            }
            if !s.photos.isEmpty {Button("Remover filtro visual"){s.photos=[];s.onlyPerson=false;s.select(s.list.first)}}
        }.padding(18).frame(width:335)
        .onChange(of:s.onlyPerson){_,_ in s.select(s.list.first)}
        .onChange(of:s.person){_,_ in s.select(s.list.first)}
    }
    var settings:some View {
        VStack(alignment:.leading,spacing:15){
            Text("Opções de captura").font(.headline)
            if s.isPanda {
                Text("Reprise do Panda Video").font(.headline)
                Stepper("Início em \(s.pandaInicio) min",value:$s.pandaInicio,in:0...1440)
                Stepper(s.pandaDuracao == 0 ? "Até o fim" : "Duração de \(s.pandaDuracao) min",value:$s.pandaDuracao,in:0...1440)
                Button("Gravação inteira"){s.pandaInicio=0;s.pandaDuracao=0}
            } else if !s.isLocal {
                Picker("YouTube",selection:$s.rewind){
                    Text("Agora").tag(false)
                    Text("Do início").tag(true)
                }.pickerStyle(.segmented)
                if s.rewind {
                    HStack {
                        Stepper("Primeiros \(s.minutes) minutos",value:Binding(
                            get:{s.minutes},set:{s.minutes = $0 == 12 ? 10 : $0}),in:2...180,step:10)
                        Button("Usar 2 min"){s.minutes=2}
                    }
                    Text("Aceita vídeos publicados e lives com retrocesso. A análise começa após baixar o intervalo.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                }
                Divider()
            }
            Picker("Seleção",selection:$s.editor){
                Text("Regras locais").tag("local")
                if #available(macOS 26.0,*) {Text("Apple Intelligence • teste").tag("apple")}
                Text(agy ? "Antigravity":"Antigravity • CLI ausente").tag("agy").disabled(!agy)
            }
            Text(s.editor=="apple" ? "Se o modelo do Mac não responder, a seleção passa para as regras locais.":s.editor=="agy" ? "Envia texto ao Antigravity e pode consumir cota. Use apenas fontes confiáveis.":"Busca falas com fechamento de 9 a 65 segundos em arquivos e de 17 a 65 segundos ao vivo.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
            Divider()
            if s.photos.isEmpty {Toggle("Acompanhar o rosto em cena",isOn:$s.tracking)}
            else {Text(s.groupFocus ? "Foco por foto em cenas individuais e em grupo." : "Planos individuais com centro fixo na posição mediana.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)}
            Toggle("Encurtar pausas acima de 2,6 s",isOn:$s.shorten)
            Text("Revise o áudio após encurtar pausas. A fala pode não ter sido reconhecida.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
            Divider()
            Button("Abrir pasta de cortes"){s.open(lib.sessions)}
        }.toggleStyle(.switch).controlSize(.small).disabled(s.active).padding(20).frame(width:330)
    }
    var queue:some View {
        VStack(spacing:15){
            HStack{
                Text("Cortes").font(.system(size:20,weight:.bold))
                Text("\(s.list.count)").font(.system(size:12,weight:.bold)).foregroundStyle(muted).padding(.horizontal,8).padding(.vertical,3).background(hairlineColor,in:Capsule())
                Spacer()
                Button{s.reloadQueue()}label:{Image(systemName:"arrow.clockwise").foregroundStyle(muted)}.buttonStyle(.plain).keyboardShortcut("r",modifiers:.command).help("Atualizar e abrir a fila (⌘R)")
                Button{s.sorted.toggle()}label:{Image(systemName:s.sorted ? "chart.bar.fill":"clock.arrow.circlepath").foregroundStyle(s.sorted ? mint:muted)}.buttonStyle(.plain).help(s.sorted ? "Ordenar por data":"Ordenar pela nota")
            }
            HStack(spacing:0){
                ForEach(0..<3,id:\.self){ i in
                    Button { s.filter=i; s.select(s.list.first) } label:{
                        Text(stages[i]).font(.system(size:12,weight:.semibold)).foregroundStyle(s.filter==i ? .white:muted).frame(maxWidth:.infinity).frame(height:28)
                            .background(s.filter==i ? Color.white.opacity(0.12):Color.clear,in:RoundedRectangle(cornerRadius:7))
                    }.buttonStyle(.plain)
                }
            }.padding(3).background(.black.opacity(0.24),in:RoundedRectangle(cornerRadius:9))
            if s.onlyPerson && !s.photos.isEmpty {
                Button{s.onlyPerson=false;s.select(s.list.first)}label:{
                    HStack {Image(systemName:"line.3.horizontal.decrease.circle");Text("Só "+s.personName).lineLimit(1);Spacer();Image(systemName:"xmark")}
                       .font(.caption.weight(.semibold)).foregroundStyle(mint)
                }.buttonStyle(.plain).help("Mostrar todos os cortes salvos")
            }
            if !s.libraryError.isEmpty {
                Text(s.libraryError).font(.caption).foregroundStyle(.yellow).fixedSize(horizontal:false,vertical:true)
            }
            if s.list.isEmpty {
                Button("Atualizar fila"){s.reloadQueue()}.buttonStyle(Pill(height:32))
                Text(["Os novos cortes aparecerão aqui.","Seus cortes aprovados aparecerão aqui.","Os cortes arquivados continuarão disponíveis aqui."][s.filter]).font(.system(size:13)).foregroundStyle(muted).padding(.top,16)
                Spacer()
            } else {
                ScrollView {
                    LazyVStack(spacing:10){ForEach(s.list){item in
                        Button{s.select(item)}label:{Card(x:item,highlighted:s.selected==item.id)}.buttonStyle(.plain).padding(1)
                    }}
                }
            }
            Button{ s.open(lib.sessions) }label:{Label("Ver arquivos no Finder",systemImage:"folder").font(.system(size:12,weight:.medium)).foregroundStyle(muted)}.buttonStyle(.plain)
        }.padding(16).frame(width:298).background(.ultraThinMaterial)
    }
    func preview(_ clip:Item)->some View {
        VStack(spacing:14){
            HStack {
                Caption("Prévia")
                Spacer()
                Button{s.player.pause();s.layers=clip}label:{Label("Camadas",systemImage:"square.3.layers.3d")}.buttonStyle(Pill(height:30)).help("B-roll e lettering com máscara")
            }
            ZStack{
                RoundedRectangle(cornerRadius:15).fill(.black.opacity(0.2))
                PlayerSurface(player:s.player).aspectRatio(9/16,contentMode:.fit).clipShape(RoundedRectangle(cornerRadius:13))
                if !s.isPlaying && s.played < 0.1, let pic=NSImage(contentsOf:clip.file("jpg")) {
                    Image(nsImage:pic).resizable().aspectRatio(9/16,contentMode:.fit).clipShape(RoundedRectangle(cornerRadius:13))
                }
                if !s.isPlaying {Image(systemName:"play.fill").font(.system(size:23,weight:.bold)).padding(19).background(.black.opacity(0.58),in:Circle())}
                Color.clear.contentShape(Rectangle()).onTapGesture{ s.play() }
            }.frame(maxWidth:.infinity,maxHeight:.infinity)
            HStack(spacing:12){
                Button{s.play()}label:{Image(systemName:s.isPlaying ? "pause.fill":"play.fill").frame(width:18)}.buttonStyle(.plain)
                Slider(value:Binding(get:{min(max(0,s.played),clip.meta.duration)},set:{s.seek($0)}),in:0...max(clip.meta.duration,0.01)).tint(accent).controlSize(.small)
                Text(timeText(s.played)+" / "+timeText(clip.meta.duration)).font(.system(size:11,design:.monospaced)).foregroundStyle(muted)
                Button{NSWorkspace.shared.activateFileViewerSelecting([clip.video])}label:{Image(systemName:"folder")}.buttonStyle(.plain).help("Revelar este MP4")
            }
        }.padding(20).frame(maxWidth:.infinity,maxHeight:.infinity).background(RadialGradient(colors:[panel,base],center:.center,startRadius:30,endRadius:380))
    }
    func info(_ x:Item)->some View {
        VStack(alignment:.leading,spacing:15){
            HStack{
                Caption(x.meta.demo ? "Demonstração  /  "+x.meta.source:x.meta.source)
                Spacer()
                Text(timeText(x.meta.offset)).font(.system(size:11,design:.monospaced)).foregroundStyle(muted)
            }
            Text(x.meta.title).font(.system(size:22,weight:.bold)).tracking(-0.4).lineLimit(3).fixedSize(horizontal:false,vertical:true)
            Button{s.details.toggle()}label:{
                HStack(spacing:13){
                    ZStack{
                        Circle().stroke(mint.opacity(0.17),lineWidth:4)
                        Circle().trim(from:0,to:Double(x.score)/100).stroke(mint,style:StrokeStyle(lineWidth:4,lineCap:.round)).rotationEffect(.degrees(-90))
                        Text("\(x.score)").font(.system(size:16,weight:.bold,design:.rounded)).foregroundStyle(mint)
                    }.frame(width:46,height:46)
                    VStack(alignment:.leading,spacing:4) {
                        Text("Nota editorial").font(.system(size:14,weight:.semibold))
                        Text("Veja os critérios da nota").font(.caption).foregroundStyle(muted)
                    }
                    Spacer()
                    Image(systemName:"info.circle").foregroundStyle(muted)
                }.padding(13).background(panel,in:RoundedRectangle(cornerRadius:16)).overlay(RoundedRectangle(cornerRadius:16).stroke(hairlineColor))
            }.buttonStyle(.plain).popover(isPresented:$s.details){
                VStack(alignment:.leading,spacing:13){
                    Text("Como a nota foi calculada").font(.headline)
                    ForEach(0..<4,id:\.self){i in
                        HStack{ Text(["Abertura","Fechamento","Ritmo","Duração"][i]);Spacer();Text("\(x.meta.scores[i]) / \([30,25,25,20][i])").monospacedDigit() }
                    }
                    Text("A nota usa palavras, pausas, pontuação e duração. A retenção real depende do público.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                    Text("Seleção por "+x.meta.method.lowercased()).font(.caption).foregroundStyle(.secondary)
                }.padding(20).frame(width:305)
            }
            HStack(spacing:20) {
                ForEach(0..<2,id:\.self){i in
                    Button{s.tab=i}label:{
                        Text(i==0 ? "Texto do post":"Transcrição").font(.system(size:13,weight:.semibold)).foregroundStyle(s.tab==i ? .white:muted).padding(.vertical,8)
                            .overlay(alignment:.bottom){Rectangle().fill(s.tab==i ? accent:Color.clear).frame(height:2)}
                    }.buttonStyle(.plain)
                }
                Spacer()
            }.overlay(alignment:.bottom){Rectangle().fill(hairlineColor).frame(height:1)}
            if s.tab==0 {
                TextEditor(text:Binding(get:{s.item?.change.copy ?? ""},set:{v in s.modify{$0.copy=v}}))
                    .font(.system(size:14)).lineSpacing(4).scrollContentBackground(.hidden)
                    .padding(10).background(panel,in:RoundedRectangle(cornerRadius:10)).overlay(RoundedRectangle(cornerRadius:10).stroke(hairlineColor)).id(x.id)
            } else {
                ScrollView {
                    LazyVStack(spacing:4){
                        ForEach(x.meta.cues.indices,id:\.self){i in
                            let cue=x.meta.cues[i]
                            let on=s.played>=cue.start && s.played<cue.end
                            Button{s.seek(cue.start);s.player.play()}label:{
                                HStack(spacing:12){
                                    Text(timeText(cue.start)).font(.system(size:11,design:.monospaced)).foregroundStyle(on ? accent:muted)
                                    Text(cue.text).font(.system(size:14));Spacer()
                                }.padding(7).background(on ? accent.opacity(0.12):Color.clear,in:RoundedRectangle(cornerRadius:6))
                            }.buttonStyle(.plain)
                        }
                    }
                }.frame(maxHeight:.infinity)
            }
            HStack{
                if s.tab==0 {
                    Button{s.postAberto=true}label:{
                        Label("Sugerir legenda",systemImage:"text.bubble").font(.system(size:12,weight:.semibold))
                    }.buttonStyle(.plain).foregroundStyle(accent)
                    .popover(isPresented:$s.postAberto){SugestaoPost(s:s,corte:x).id(x.id)}
                }
                else {Text("Clique para ouvir").foregroundStyle(muted).font(.caption)}
                Spacer()
                Button{
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(s.tab==0 ? x.change.copy:x.meta.cues.map{$0.text}.joined(separator:" "),forType:.string)
                    s.toast("Texto copiado")
                }label:{Label("Copiar",systemImage:"doc.on.doc").font(.system(size:12,weight:.semibold))}.buttonStyle(.plain)
            }
            Divider()
            HStack(spacing:10){
                if x.stage==0 {
                    Button{s.move(2)}label:{Label("Arquivar",systemImage:"archivebox")}.buttonStyle(Pill(height:43))
                    Button{if x.meta.source.contains("• conferir voz •"){s.confirmVoice=true}else{s.move(1)}}label:{Label("Aprovar",systemImage:"checkmark").frame(maxWidth:.infinity)}.buttonStyle(Pill(fill:accent,ink:.black,height:43))
                } else {
                    Button{s.move(0)}label:{Label("Voltar para a fila",systemImage:"arrow.uturn.left").frame(maxWidth:.infinity)}.buttonStyle(Pill(height:43))
                }
            }
        }.padding(20).frame(width:356).frame(maxHeight:.infinity).background(.ultraThinMaterial)
    }
    var body:some View {
        VStack(spacing:0){
            top
            Divider()
            HStack(spacing:0){
                queue
                Divider()
                if let clip=s.item {
                    preview(clip)
                    Divider()
                    info(clip)
                } else {
                    VStack(spacing:14){
                        Image(systemName:s.active ? "waveform":"film.stack").font(.system(size:41)).foregroundStyle(accent)
                        Text(s.active ? "Analisando a fala" : ["Revisão em dia","Nenhum corte aprovado","Arquivo vazio"][s.filter]).font(.title2.bold())
                        Text(s.active ? "Assim que uma ideia fechar, o corte vai aparecer na fila.":"Cole o link de uma live ou escolha uma gravação.").foregroundStyle(muted)
                        if s.filter != 0 {Button("Ver revisão"){s.filter=0;s.select(s.list.first)}.buttonStyle(Pill())}
                    }.frame(maxWidth:.infinity,maxHeight:.infinity)
                }
            }
        }.frame(minWidth:1030,minHeight:696).background(LinearGradient(colors:[panel,base],startPoint:.topLeading,endPoint:.bottomTrailing)).foregroundStyle(.white).preferredColorScheme(.dark).tint(accent)
        .sheet(isPresented:$s.tutorial,onDismiss:{UserDefaults.standard.set(true,forKey:"tutorial080")}){
            Tutorial {s.tutorial=false}
        }
        .sheet(item:$s.layers){clip in Camadas(s:s,clip:clip,root:workspace)}
        .onReceive(clock){_ in if s.layers==nil {s.refresh()}}
        .onReceive(NotificationCenter.default.publisher(for:NSApplication.didBecomeActiveNotification)){_ in s.refresh()}
        .alert("A voz é da pessoa escolhida?",isPresented:$s.confirmVoice){
            Button("Sim, aprovar"){s.move(1)}
            Button("Rever o vídeo",role:.cancel){}
        }message:{Text("A triagem compara imagens. Confirme que não há falas de outras pessoas ou participação apenas no telão.")}
        .alert("Usar o Antigravity?",isPresented:$s.approveExternal){
            Button("Usar Antigravity"){s.start()}
            Button("Cancelar",role:.cancel){}
        }message:{Text("A transcrição será enviada ao Antigravity. Essa opção pode consumir a cota da conta.")}
        .onReceive(NotificationCenter.default.publisher(for:NSApplication.willTerminateNotification)){_ in s.stop()}
        .onDisappear{s.player.pause();s.stop()}
    }
}
struct Tutorial:View {
    let fechar:()->Void
    private func passo(_ icone:String,_ titulo:String,_ texto:String)->some View {
        HStack(alignment:.top,spacing:14){
            Image(systemName:icone).font(.title3).frame(width:34,height:34)
                .foregroundStyle(accent).background(accent.opacity(0.12),in:RoundedRectangle(cornerRadius:9))
            VStack(alignment:.leading,spacing:4){
                Text(titulo).font(.headline)
                Text(texto).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
            }
        }
    }
    var body:some View {
        VStack(alignment:.leading,spacing:20){
            Text("Seu primeiro corte").font(.system(size:26,weight:.bold,design:.rounded))
            passo("film","Escolha uma fala","Clique em Vídeos para abrir uma gravação. Para testar um link do YouTube, selecione Do início e Usar 2 min nos ajustes.")
            passo("person.crop.circle","Defina o foco","Em Pessoa, escolha fotos de quem vai aparecer. Deixe sem foto para acompanhar o rosto em cena.")
            passo("text.magnifyingglass","Busque uma fala","Em Palavras-chave, separe expressões por vírgulas. Deixe vazio para a seleção automática.")
            passo("textformat","Ajuste a legenda","Em Estilo → Studio, clique na cor de Destaque. Você também pode importar uma fonte TTF ou OTF.")
            passo("checkmark.circle","Gere e revise","Clique em Gerar cortes ou Buscar do início. Em Revisão, confira a voz e as legendas. Em Texto do post, use Sugerir legenda para Reels e Shorts.")
            Divider()
            HStack {
                Text("Reabra pelo botão Tutorial.").font(.caption).foregroundStyle(.secondary)
                Spacer()
                Button("Começar",action:fechar).buttonStyle(Pill(fill:accent,ink:.black)).keyboardShortcut(.defaultAction)
            }
        }.padding(28).frame(width:490).background(base).preferredColorScheme(.dark)
    }
}
@main struct CortesStudio:App {
    @StateObject private var store=Store()
    init(){SingleStudio.enter()}
    var body: some Scene {
        Window("Cortes Studio",id:"studio"){
            Screen(s:store)
        }.defaultSize(width:1170,height:775).windowResizability(.contentMinSize)
    }
}
