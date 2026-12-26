import Foundation

package struct PrivateHeaderKitSymbol: Equatable, Sendable {
    package enum Visibility: String, Sendable {
        case export
        case local
    }

    package let name: String
    package let demangledName: String
    package let visibility: Visibility

    package init(name: String, demangledName: String, visibility: Visibility) {
        self.name = name
        self.demangledName = demangledName
        self.visibility = visibility
    }
}

package struct PrivateHeaderKitSymbolList: Equatable, Sendable {
    package let imagePath: String
    package let symbols: [PrivateHeaderKitSymbol]

    package init(imagePath: String, symbols: [PrivateHeaderKitSymbol]) {
        self.imagePath = imagePath
        self.symbols = symbols
    }

    package var tsv: String {
        var result = "# image\t\(Self.escape(imagePath))\nvisibility\tname\tdemangled_name\n"
        for symbol in symbols {
            result += "\(symbol.visibility.rawValue)\t\(Self.escape(symbol.name))\t\(Self.escape(symbol.demangledName))\n"
        }
        return result
    }

    package init(tsv: String) throws {
        let lines = tsv.utf8.split(separator: UInt8(ascii: "\n"), omittingEmptySubsequences: false)
        let imagePrefix = "# image\t".utf8
        guard lines.count >= 2, lines[0].starts(with: imagePrefix), lines[0].last != UInt8(ascii: "\r"),
              lines[1].elementsEqual("visibility\tname\tdemangled_name".utf8)
        else { throw ParseError.invalidHeader }
        imagePath = try Self.unescape(lines[0].dropFirst(imagePrefix.count))
        var symbols: [PrivateHeaderKitSymbol] = []
        symbols.reserveCapacity(lines.count - 2)
        for (index, line) in lines.dropFirst(2).enumerated() {
            if line.isEmpty, index == lines.count - 3 { continue }
            let fields = line.split(separator: UInt8(ascii: "\t"), omittingEmptySubsequences: false)
            guard fields.count == 3, line.last != UInt8(ascii: "\r"),
                  let visibility = PrivateHeaderKitSymbol.Visibility(rawValue: String(decoding: fields[0], as: UTF8.self))
            else { throw ParseError.invalidRow(index + 3) }
            symbols.append(.init(
                name: try Self.unescape(fields[1]),
                demangledName: try Self.unescape(fields[2]),
                visibility: visibility
            ))
        }
        self.symbols = symbols
    }

    package enum ParseError: Error, CustomStringConvertible {
        case invalidHeader
        case invalidRow(Int)
        case invalidEscape

        package var description: String {
            switch self {
            case .invalidHeader: "invalid symbol-list header"
            case .invalidRow(let line): "invalid symbol-list row at line \(line)"
            case .invalidEscape: "invalid escape in symbol list"
            }
        }
    }

    package static func escape(_ value: String) -> String {
        guard value.utf8.contains(where: { byte in
            byte == UInt8(ascii: "\\") || byte == UInt8(ascii: "\t")
                || byte == UInt8(ascii: "\n") || byte == UInt8(ascii: "\r")
        }) else { return value }
        return value.replacingOccurrences(of: "\\", with: "\\\\")
            .replacingOccurrences(of: "\t", with: "\\t")
            .replacingOccurrences(of: "\n", with: "\\n")
            .replacingOccurrences(of: "\r", with: "\\r")
    }

    private static func unescape(_ bytes: Substring.UTF8View) throws -> String {
        let value = String(decoding: bytes, as: UTF8.self)
        guard bytes.contains(UInt8(ascii: "\\")) else { return value }
        var result = ""
        var iterator = value.makeIterator()
        while let character = iterator.next() {
            guard character == "\\" else {
                result.append(character)
                continue
            }
            switch iterator.next() {
            case "\\": result.append("\\")
            case "t": result.append("\t")
            case "n": result.append("\n")
            case "r": result.append("\r")
            default: throw ParseError.invalidEscape
            }
        }
        return result
    }
}
