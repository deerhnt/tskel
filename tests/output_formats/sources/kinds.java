interface First {}
interface Second {}
abstract class Base { protected abstract int calculate(); }
class Child extends Base implements First, Second {
    int first = initialize(1), second = 2;
    protected int calculate() { return 1; }
}
enum Mode { ON, OFF }
