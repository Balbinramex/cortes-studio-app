import Foundation
let sets = ["icp4":"16x16","icp5":"32x32","icp6":"32x32@2x","ic07":"128x128","ic08":"256x256","ic09":"512x512","ic10":"512x512@2x","ic11":"16x16@2x","ic12":"32x32@2x","ic13":"128x128@2x","ic14":"256x256@2x"]
func chunk(_ tag:String, _ bytes:Data)->Data {
    var n=UInt32(bytes.count+8).bigEndian
    return Data(tag.utf8)+Data(bytes:&n,count:4)+bytes
}
var payload=Data()
for tag in sets.keys.sorted() {
    let png=try Data(contentsOf:URL(fileURLWithPath:"work/app/App.iconset/icon_"+sets[tag]!+".png"))
    payload+=chunk(tag,png)
}
try chunk("icns",payload).write(to:URL(fileURLWithPath:"work/app/App.icns"))
