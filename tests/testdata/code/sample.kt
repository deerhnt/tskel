interface Reader {
    fun read(value: Int): String
}
class Sample : Reader {
    constructor(value: Int) {}
    override fun read(value: Int): String = ""
    internal fun hidden(value: Int = 2): Unit {}
}
object Settings {
    const val LIMIT: Int = 5
}
