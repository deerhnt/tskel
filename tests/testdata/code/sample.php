<?php
class Sample extends Base {
    public const LIMIT = 5;
    public function __construct(int $value) {}
    public function read(?string $value = null): ?string { return $value; }
    protected static function hidden(int $value = 2): void {}
}
function greet(string $name = "guest"): string { return $name; }
