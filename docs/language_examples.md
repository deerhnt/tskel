# Language Examples

[Documentation](README.md) / Language Examples

These examples show excerpts from actual text output for five supported
languages. Run them from the `tskel` project directory after following
[Getting Started](getting_started.md). Each disables documentation comments
and leaves the default `auto` style selected.
The generated document also contains a file heading; operational/source status
is sent separately to stderr. Extracted
outlines omit method bodies and are not complete programs.

## Python

Source: [examples/basic/sample.py](../examples/basic/sample.py).

One method in the source class is:

```python
    @staticmethod
    def add(a: int, b: int) -> int:
        """Add two numbers."""
        return a + b
```

```sh
tskel examples/basic/sample.py --comment=0
```

The `Calculator` section includes:

```text
class Calculator:
  MAX_RETRIES: Final[int]

  def __init__(self, repo: Repository, logger: Logger) -> None:

  @property
  def repository(self) -> Repository:

  @staticmethod
  def add(a: int, b: int) -> int:
```

Built-in comment tags still appear because their setting is independent of
documentation comments.

## JavaScript

Source: [examples/basic/sample.js](../examples/basic/sample.js).

One method in the source class uses JSDoc types:

```javascript
  /**
   * @param {number} a
   * @param {number} b
   * @returns {number}
   */
  add(a, b) {
    return a + b;
  }
```

```sh
tskel examples/basic/sample.js --comment=0
```

The outline includes the function and class signatures:

```text
function greet(name: string): void

class Calculator
  static MAX_RETRIES

 constructor(repo: Repository, logger: Logger)

 add(a: number, b: number): number

 multiply(a: number, b: number): number
```

The sample's JSDoc supplies the displayed types.

## Java

Source: [examples/basic/sample.java](../examples/basic/sample.java).

One method in the source class is:

```java
    public void run() {
        System.out.println(legacy_client);
    }
```

```sh
tskel examples/basic/sample.java --comment=0
```

The result includes the class, constants, constructor, and method:

```text
class RetryPolicy
  static final int MAX_RETRIES

  static final String legacy_client

  public RetryPolicy(Repository repo, Logger logger)

  public void run()
```

Use `--public-only` to restrict class methods and constructors by visibility;
class constants remain included.

## TypeScript

Source: [examples/basic/sample.ts](../examples/basic/sample.ts).

The source class includes these fields:

```typescript
    static readonly MAX_RETRIES: number = 3;
    private retryCount: number = 0;
```

```sh
tskel examples/basic/sample.ts --comment=0
```

The result preserves the type annotations and modifiers:

```text
class RetryPolicy
  static readonly MAX_RETRIES: number

 public constructor(repo: Repository, logger: Logger)

 public run(): void
```

The ordinary instance field `retryCount` is not shown in this text outline;
the class constant is. Diagram output can include attributes.

## PHP

Source: [examples/basic/sample.php](../examples/basic/sample.php).

```sh
tskel examples/basic/sample.php --comment=0
```

**Result:**

```text
## sample.php

function greet(string $name): void

class Basic


class Calculator extends Basic
  const MAX_RETRIES

  public function __construct(Repository $repo, Logger $logger)

  public static function add(int $a, int $b): int

  public function multiply(int $a, int $b): int
```

The outline shows inheritance, parameter types, and the difference between
static and instance methods.

For all supported languages and suffixes, see [Configuration](configuration/configuration.md#languages).
Use [Output Formats](reports/output_formats.md) to choose `simple`, another language
style, or a class diagram for the same input.
