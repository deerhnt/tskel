trait Reader { def read(value: Int): String }
class Sample extends Base with Reader {
    val LIMIT: Int = 5
    def this(value: Int) = { this() }
    override final def read(value: Int): String = ""
    private def hidden(value: Int = 2): Unit = ()
    def combine(first: Int)(second: String): String = second
}
