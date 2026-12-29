import Foundation
import PDFKit
for path in CommandLine.arguments.dropFirst() {
  let url = URL(fileURLWithPath:path)
  guard let doc = PDFDocument(url:url) else {continue}
  var out = ""
  for i in 0..<doc.pageCount {
    out += (doc.page(at:i)?.string ?? "")+"\n"
  }
  try out.write(to: url.deletingPathExtension().appendingPathExtension("txt"), atomically:true, encoding:.utf8)
}
