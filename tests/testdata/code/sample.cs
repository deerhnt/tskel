interface Reader { string Read(int value); }
class Sample : Base, Reader {
    public const int LIMIT = 5;
    public Sample(int value) {}
    public string Read(int value = 2) { return ""; }
    protected static void Hidden(params string[] values) {}
}
