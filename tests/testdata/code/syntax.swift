let TOP_LEVEL: Int = 901
class Base {}
protocol Reader { func public_read(value: Int) -> Int }
protocol ExtendedReader: Reader {}
class Sample: Base, ExtendedReader {
    public static let PUBLIC_LIMIT: Int = 101
    private static let PRIVATE_LIMIT: Int = 103
    var mutable_field: Int = 0
    static var mutable_field_static: Int = 0
    public func public_read(value: Int = 1) -> Int { return value }
    private func private_read() {}
    fileprivate func file_read() {}
    internal func internal_read() {}
    public static func public_static(value: Int) -> Int { return value }
    private static func private_static(value: Int) -> Int { return value }
    public class func class_read() -> Int { return 1 }
    public final func final_read(_ values: String...) -> Int { return values.count }
}
