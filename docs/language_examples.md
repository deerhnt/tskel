# Language Examples

[Documentation](README.md) / Language Examples

These examples show excerpts from actual text output for four supported
languages. Run them from the `tskel` project directory after following
[Getting Started](getting_started.md). Each uses the sample display settings,
disables documentation comments, and leaves the default `auto` style selected.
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
tskel examples/basic/sample.py --config=examples/basic/tskel.yaml --comment=0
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
tskel examples/basic/sample.js --config=examples/basic/tskel.yaml --comment=0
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
tskel examples/basic/sample.java --config=examples/basic/tskel.yaml --comment=0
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
tskel examples/basic/sample.ts --config=examples/basic/tskel.yaml --comment=0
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

For all supported languages and suffixes, see [Configuration](configuration/configuration.md#languages).
Use [Output Formats](reports/output_formats.md) to choose `simple`, another language
style, or a class diagram for the same input.
