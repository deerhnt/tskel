class Sample extends Base {
    static readonly LIMIT: number = 5;
    constructor(private value: number) { super(); }
    read(value?: number): string { return String(value); }
    protected hidden(value: number = 2): void {}
}
function greet(name: string = "guest"): string { return name; }
function View() { return <div>hello</div>; }
