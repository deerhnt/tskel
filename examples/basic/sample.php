<?php
/**
 * Sample PHP module for tree-sitter parsing.
 */
function greet(string $name): void {
    echo "Hello, " . $name . "!\n";
}

/**
 * Basic class
 */
class Basic {

}

/**
 * Simple calculator class
 */
class Calculator extends Basic {
    public const MAX_RETRIES = 3;

    public function __construct(Repository $repo, Logger $logger) {
        $this->repo = $repo;
        $this->logger = $logger;
    }

    /** Add two numbers. */
    static public function add(int $a, int $b): int {
        return $a + $b;
    }

    /** Multiply two numbers. */
    public function multiply(int $a, int $b): int {
        return $a * $b;
    }
}

$legacy_client = 'legacy-service';
// @audit: Track emitted output.

$calc = new Calculator();
$result = $calc->add(5, 3);
echo $legacy_client;
echo "5 + 3 = " . $result . "\n";

greet("World");
?>
