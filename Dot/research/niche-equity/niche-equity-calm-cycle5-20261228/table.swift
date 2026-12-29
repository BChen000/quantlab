import Foundation
import PDFKit
for path in CommandLine.arguments.dropFirst() {
  let url = URL(fileURLWithPath:path)
  guard let doc=PDFDocument(url:url),let p=doc.page(at:0),let s=p.string else {continue}
  let ns=s as NSString
  let label=ns.range(of:"GL W L")
  guard label.location != NSNotFound,let sel=p.selection(for:label) else {continue}
  let b=sel.bounds(for:p)
  let pageRect=p.bounds(for:.mediaBox)
  let row=CGRect(x:pageRect.minX,y:b.minY-1,width:pageRect.width,height:b.height+2)
  let result=p.selection(for:row)?.string ?? ""
  print("\(url.deletingPathExtension().lastPathComponent) | \(b) | \(result.replacingOccurrences(of:"\n",with:" "))")
}
