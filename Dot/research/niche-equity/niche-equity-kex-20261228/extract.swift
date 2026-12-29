import Foundation
import PDFKit
for name in CommandLine.arguments.dropFirst() {
 let url=URL(fileURLWithPath:name)
 guard let doc=PDFDocument(url:url) else { print("FAIL: \(name)");continue }
 let s=(0..<min(3,doc.pageCount)).map { i in "PAGE \(i+1)\n" + (doc.page(at:i)?.string ?? "") }.joined(separator:"\n")
 try! s.write(to:url.deletingPathExtension().appendingPathExtension("txt"),atomically:true,encoding:.utf8)
}
