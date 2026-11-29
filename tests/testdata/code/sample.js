class Sample extends Base {
    static LIMIT = 5;
    constructor(value) { super(); this.value = value; }
    /** @param {number} value
     * @returns {string} */
    read(value) { return String(value); }
    async load(value = "a  b") { return value; }
    #hidden() {}
}
function greet(name = "guest") { return name; }
