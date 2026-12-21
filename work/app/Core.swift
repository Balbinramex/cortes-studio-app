import Foundation
struct Cue: Codable { let start: Double; let end: Double; let text: String }
struct Metadata: Codable {
    var title:String
    var copy:String
    let source:String
    let duration:Double
    let offset:Double
    let method:String
    let scores:[Int]
    let demo:Bool
    let cues:[Cue]
}
struct Change: Codable {
    var stage:Int
    var copy:String
}
struct Item: Identifiable {
    let dir:URL
    let base:String
    let meta:Metadata
    var change:Change
    var id:String {dir.lastPathComponent+"-"+base}
    var score:Int {meta.scores.reduce(0,+)}
    func file(_ ext:String)-> URL {dir.appendingPathComponent(base+"."+ext)}
    var stage:Int {change.stage}
    var video:URL {file("mp4")}
}
func timeText(_ d:Double)->String {
    let n=Int(d.isFinite ? max(0,d):0)
    return n>=3600 ? String(format:"%d:%02d:%02d",n/3600,n/60%60,n%60):String(format:"%02d:%02d",n/60,n%60)
}
struct Library {
    let root:URL
    let fs=FileManager.default
    var sessions:URL {root.appendingPathComponent("Meus Cortes")}
    var approved:URL {root.appendingPathComponent("Aprovados")}
    func all(_ old:[Item]=[]) -> [Item] {
        let index=Dictionary(uniqueKeysWithValues:old.map{($0.id,$0)})
        var list:[Item]=[]
        for dir in (try? fs.contentsOfDirectory(at:sessions,includingPropertiesForKeys:nil,options:.skipsHiddenFiles)) ?? [] {
            for path in (try? fs.contentsOfDirectory(at:dir,includingPropertiesForKeys:nil,options:.skipsHiddenFiles)) ?? [] where path.lastPathComponent.hasSuffix(".meta.json") {
                let name=String(path.lastPathComponent.dropLast(10))
                guard name.range(of:"^corte-[0-9]+$",options:.regularExpression) != nil else {continue}
                if let item=index[dir.lastPathComponent+"-"+name] {
                    if fs.fileExists(atPath:item.video.path) {list.append(item)}
                    continue
                }
                guard let raw=try? Data(contentsOf:path),
                      let meta=try? JSONDecoder().decode(Metadata.self,from:raw),meta.scores.count==4 else {continue}
                var item=Item(dir:dir,base:name,meta:meta,change:Change(stage:0,copy:meta.copy))
                guard fs.fileExists(atPath:item.video.path) else {continue}
                if let data=try? Data(contentsOf:item.file("review.json")),let change=try? JSONDecoder().decode(Change.self,from:data) {item.change=change}
                list.append(item)
            }
        }
        return list.sorted { $0.id > $1.id }
    }
    func persist(_ item:Item) throws {
        let out=approved.appendingPathComponent(item.id)
        if item.stage==1 {
            try fs.createDirectory(at:out,withIntermediateDirectories:true)
            for ext in ["mp4","srt","ass"] {
                let from=item.file(ext),to=out.appendingPathComponent(item.id+"."+ext)
                if !fs.fileExists(atPath:to.path) && fs.fileExists(atPath:from.path) {
                    do {try fs.linkItem(at:from,to:to)} catch {try fs.copyItem(at:from,to:to)}
                }
            }
            try item.change.copy.write(to:out.appendingPathComponent("Texto.txt"),atomically:true,encoding:.utf8)
        } else if fs.fileExists(atPath:out.path) {
            let target=root.appendingPathComponent("Histórico").appendingPathComponent(item.id+"-"+UUID().uuidString.prefix(6))
            try fs.createDirectory(at:target.deletingLastPathComponent(),withIntermediateDirectories:true)
            try fs.moveItem(at:out,to:target)
        }
        try JSONEncoder().encode(item.change).write(to:item.file("review.json"),options:.atomic)
    }
}
