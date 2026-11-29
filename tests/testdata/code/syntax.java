class Base {}
interface Reader { int public_read(int value); }
interface ExtendedReader extends Reader {}
abstract class Sample extends Base implements ExtendedReader {
    public static final int PUBLIC_LIMIT = 101;
    protected static final int PROTECTED_LIMIT = 102;
    private static final int PRIVATE_LIMIT = 103;
    public int mutable_field = 0;
    public static int mutable_field_static = 0;
    public int public_read(int value) { return value; }
    protected void protected_read() {}
    private void private_read() {}
    void package_read() {}
    public static int public_static(int value) { return value; }
    private static int private_static(int value) { return value; }
    public abstract int abstract_read();
    public final int final_read(String... values) { return values.length; }
}
class GenericBase<T> {}
interface GenericReader<T> { T generic_read(T value); }
interface Writer {}
abstract class GenericSample extends GenericBase<String> implements GenericReader<String>, Writer {
    public abstract String generic_read(String value);
}
