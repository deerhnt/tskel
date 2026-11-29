object Settings {
    val PUBLIC_LIMIT: Int = 101
    private val PRIVATE_LIMIT: Int = 103
    var mutable_field: Int = 0
    def public_static(value: Int): Int = value
    private def private_static(value: Int): Int = value
}
class Base
trait Reader { def public_read(value: Int): Int }
trait ExtendedReader extends Reader
abstract class Sample extends Base with ExtendedReader {
    def public_read(value: Int = 1): Int = value
    protected def protected_read(): Unit = ()
    private def private_read(): Unit = ()
    def abstract_read(): Int
    final def final_read(values: String*): Int = values.size
}
