const val TOP_LEVEL: Int = 901
open class Base
interface Reader {
    fun read_contract(): Int
}
abstract class Sample : Base(), Reader {
    var mutable_field: Int = 0
    public fun public_read(value: Int = 1): Int = value
    protected fun protected_read(): Unit {}
    private fun private_read(): Unit {}
    internal fun internal_read(): Unit {}
    abstract fun abstract_read(): Int
    abstract override fun read_contract(): Int
    open fun virtual_read(vararg values: String): Int = values.size
    companion object {
        public const val PUBLIC_LIMIT: Int = 101
        private const val PRIVATE_LIMIT: Int = 103
        public fun public_static(value: Int): Int = value
        private fun private_static(value: Int): Int = value
    }
}
