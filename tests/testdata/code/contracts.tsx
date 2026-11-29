export class Sample {
    constructor(value: number) {}
    static async read(value: number): Promise<number> { return value; }
    protected hidden(): void {}
}
function constructor(value: number): number { return value; }
