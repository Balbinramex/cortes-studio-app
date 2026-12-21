import Foundation

@main struct Fila {
    static func main() throws {
        let fs=FileManager.default
        let root=fs.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let lib=Library(root:root)
        defer { try? fs.removeItem(at:root) }
        let meta=Metadata(title:"Conversa",copy:"Teste",source:"Convidada • Conversa",duration:9,offset:0,method:"Teste",scores:[1,2,3,4],demo:false,cues:[])
        var items=lib.all()
        precondition(items.isEmpty)
        for session in ["iPhone","YouTube"] {
            let dir=lib.sessions.appendingPathComponent(session)
            try fs.createDirectory(at:dir,withIntermediateDirectories:true)
            let base=dir.appendingPathComponent("corte-001")
            try JSONEncoder().encode(meta).write(to:base.appendingPathExtension("meta.json"))
            precondition(lib.all(items).count==items.count)
            try Data().write(to:base.appendingPathExtension("mp4"))
            let updated=lib.all(items)
            precondition(updated.count==items.count+1)
            items=updated
        }
        precondition(items.allSatisfy{$0.stage==0 && $0.meta.source.hasPrefix("Convidada •")})
        try JSONEncoder().encode(Change(stage:1,copy:"OK")).write(to:items[0].file("review.json"))
        precondition(lib.all().filter{$0.stage==1}.count==1)
        try fs.removeItem(at:items[0].video)
        precondition(lib.all(items).count==1)
        print("Fila OK")
    }
}
