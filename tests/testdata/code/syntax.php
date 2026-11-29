<?php
const TOP_LEVEL = 901;
class Base {}
interface Reader { public function public_read(int $value = 1): int; }
interface Writer {}
interface ExtendedReader extends Reader, Writer {}
abstract class Sample extends Base implements ExtendedReader {
    public const PUBLIC_LIMIT = 101;
    protected const PROTECTED_LIMIT = 102;
    private const PRIVATE_LIMIT = 103;
    public int $mutable_field = 0;
    public static int $mutable_field_static = 0;
    public function public_read(int $value = 1): int { return $value; }
    protected function protected_read(): void {}
    private function private_read(): void {}
    public static function public_static(int $value): int { return $value; }
    private static function private_static(int $value): int { return $value; }
    abstract public function abstract_read(): int;
    final public function final_read(string ...$values): int { return count($values); }
}
