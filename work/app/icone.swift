import Foundation
import CoreGraphics
import ImageIO
let rgb = CGColorSpaceCreateDeviceRGB()
let files = [(16,"16x16"),(32,"16x16@2x"),(32,"32x32"),(64,"32x32@2x"),(128,"128x128"),(256,"128x128@2x"),(256,"256x256"),(512,"256x256@2x"),(512,"512x512"),(1024,"512x512@2x")]
for (w,name) in files {
 let c=CGContext(data:nil,width:w,height:w,bitsPerComponent:8,bytesPerRow:0,space:rgb,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
 let scale=CGFloat(w)/1024
 c.scaleBy(x:scale,y:scale)
 c.addPath(CGPath(roundedRect:CGRect(x:74,y:74,width:876,height:876),cornerWidth:204,cornerHeight:204,transform:nil))
 c.clip()
 let gradient=CGGradient(colorsSpace:rgb,colors:[CGColor(red:1,green:0.58,blue:0.28,alpha:1),CGColor(red:1,green:0.235,blue:0.10,alpha:1)] as CFArray,locations:[0,1])!
 c.drawLinearGradient(gradient,start:CGPoint(x:300,y:960),end:CGPoint(x:730,y:60),options:[.drawsBeforeStartLocation,.drawsAfterEndLocation])
 c.setFillColor(CGColor(red:0.06,green:0.07,blue:0.09,alpha:1))
 c.move(to:CGPoint(x:340,y:744));c.addQuadCurve(to:CGPoint(x:406,y:785),control:CGPoint(x:340,y:821))
 c.addLine(to:CGPoint(x:797,y:551));c.addQuadCurve(to:CGPoint(x:797,y:473),control:CGPoint(x:864,y:512))
 c.addLine(to:CGPoint(x:406,y:239));c.addQuadCurve(to:CGPoint(x:340,y:280),control:CGPoint(x:340,y:203));c.closePath()
 c.clip()
 c.addRect(CGRect(x:0,y:0,width:1024,height:1024))
 c.move(to:CGPoint(x:338,y:160));c.addLine(to:CGPoint(x:560,y:851));c.addLine(to:CGPoint(x:636,y:851));c.addLine(to:CGPoint(x:414,y:160));c.closePath()
 c.drawPath(using:.eoFill)
 let url=URL(fileURLWithPath:"work/app/App.iconset/icon_"+name+".png")
 let d=CGImageDestinationCreateWithURL(url as CFURL, "public.png" as CFString,1,nil)!
 CGImageDestinationAddImage(d,c.makeImage()!,nil)
 precondition(CGImageDestinationFinalize(d))
}
