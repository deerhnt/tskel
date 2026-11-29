interface Reader { String read(int value); }
class Sample extends Base implements Reader {
    public static final int LIMIT = 5;
    public Sample(int value) {}
    public final String read(int value) { return ""; }
    protected static void hidden(String... values) {}
}
