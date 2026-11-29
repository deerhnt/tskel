protocol Reader { func read(value: Int) -> String }
class Sample: Base, Reader {
    static let LIMIT: Int = 5
    init(value: Int) {}
    public func read(value: Int = 2) -> String { return "" }
    private func hidden(value: Int) async throws -> String { return "" }
}
extension Sample {
    func build(value: Int) -> String { return "" }
}
