const TOP_LEVEL: number = 901;
class Base {}
interface Reader { public_read(value: number): number; }
interface ExtendedReader extends Reader { load(...values: number[]): Promise<number[]>; }
abstract class Sample extends Base implements ExtendedReader {
    public static readonly PUBLIC_LIMIT: number = 101;
    protected static readonly PROTECTED_LIMIT: number = 102;
    private static readonly PRIVATE_LIMIT: number = 103;
    public mutable_field: number = 0;
    public static mutable_field: number = 0;
    public public_read(value: number = 1): number { return value; }
    protected protected_read(): void {}
    private private_read(): void {}
    public static public_static(value: number): number { return value; }
    private static private_static(value: number): number { return value; }
    public abstract abstract_read(): number;
    public async load(...values: number[]): Promise<number[]> { return values; }
    public get value(): number { return 1; }
    public set value(value: number) {}
}
function View() { return <main><span>Sample</span></main>; }
class GenericBase<T> {}
interface GenericReader<T> { generic_read(value: T): T; }
interface Writer {}
abstract class GenericSample extends GenericBase<string> implements GenericReader<string>, Writer {
    public abstract generic_read(value: string): string;
}
