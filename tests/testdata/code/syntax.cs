class Base {}
interface Reader { int public_read(int value); }
interface ExtendedReader : Reader {}
abstract class Sample : Base, ExtendedReader {
    public const int PUBLIC_LIMIT = 101;
    protected const int PROTECTED_LIMIT = 102;
    private const int PRIVATE_LIMIT = 103;
    public static readonly int READONLY_LIMIT = 104;
    public int mutable_field = 0;
    public static int mutable_field_static = 0;
    public int public_read(int value = 1) { return value; }
    protected void protected_read() {}
    private void private_read() {}
    internal void internal_read() {}
    public static int public_static(int value) { return value; }
    private static int private_static(int value) { return value; }
    public abstract int abstract_read();
    public virtual int virtual_read(params string[] values) { return values.Length; }
}
