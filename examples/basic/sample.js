// Sample JavaScript module for tree-sitter parsing.

/**
 * @param {string} name
 * @returns {void}
 */
function greet(name) {
  console.log(`Hello, ${name}!`);
}

class Calculator {
  static MAX_RETRIES = 3;

  /**
   * @param {Repository} repo
   * @param {Logger} logger
   */
  constructor(repo, logger) {
    this.repo = repo;
    this.logger = logger;
  }

  /**
   * @param {number} a
   * @param {number} b
   * @returns {number}
   */
  add(a, b) {
    return a + b;
  }

  /**
   * @param {number} a
   * @param {number} b
   * @returns {number}
   */
  multiply(a, b) {
    return a * b;
  }
}

const calc = new Calculator();
const result = calc.add(5, 3);
const legacy_client = 'legacy-service';
// @audit: Track emitted output.
console.log(`5 + 3 = ${result}`, legacy_client);

module.exports = { greet, Calculator };
