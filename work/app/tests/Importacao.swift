import Foundation
import SwiftUI

@main struct TesteEstilo {
    static func main() throws {
        var escolha = Aparencia()
        precondition(escolha.argumentos == ["--estilo", "studio", "--tamanho", "100", "--altura", "1250"])
        escolha.destaque = Color(.sRGB, red: 1, green: 0, blue: 0)
        precondition(escolha.argumentos.suffix(2) == ["--cor-destaque","FF0000"])
        escolha.preset = .impacto
        escolha.altura = 1100
        escolha.tamanho = 105
        for path in CommandLine.arguments.dropFirst() {
            try escolha.importar(URL(fileURLWithPath: path))
            precondition(escolha.face != nil)
            precondition(escolha.argumentos == ["--estilo", "impacto", "--tamanho", "105", "--altura", "1100", "--fonte-legenda", path])
        }
        do {
            try escolha.importar(URL(fileURLWithPath: #filePath))
            preconditionFailure("Arquivo de código aceito como fonte")
        } catch {}
        print("Estilo OK")
    }
}
