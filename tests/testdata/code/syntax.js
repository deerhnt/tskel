const TOP_LEVEL = 901;
class Base {}
class Sample extends Base {
    static PUBLIC_LIMIT = 101;
    static #PRIVATE_LIMIT = 103;
    mutable_field = 0;
    static mutable_field = 0;
    public_read(value = 1) { return value; }
    #private_read() {}
    static public_static(value) { return value; }
    static #private_static(value) { return value; }
    async load(...values) { return values; }
    get value() { return 1; }
    set value(value) {}
}
