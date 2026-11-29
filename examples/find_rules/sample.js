/* @audit: review greeting output.
 * Confirm the greeting before release.
 */
// SHARED_TOKEN identifies the audit example.
const marker = "literal_marker";
const sharedToken = "SHARED_TOKEN";

function greet(name) {
    console.log(`Hello, ${name}!`);
    return `Hello, ${name}!`;
}
