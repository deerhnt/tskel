# Language syntax fixtures

`sample.*` covers the basic outline. `edge-cases.*` and `contracts.*` retain
previous regressions. `syntax.*` adds the representative syntax below.
Assertions live in `tests/test_language_syntax.py` and use real Tree-sitter
parsers, native/simple text output, declaration metadata, and diagram graphs.

| Language | Access and related functions | Constants and other declarations | Inheritance/implementation |
| --- | --- | --- | --- |
| Python | Public/protected/private naming; static/class/abstract methods; property | Typed constants, ordinary field, module constant | Multiple bases |
| JavaScript | Public/private methods; static/async methods; get/set | Uppercase static fields, private constant, mutable fields | `extends` |
| TypeScript/TSX | Public/protected/private; static/abstract/async; get/set | Static readonly constants and mutable fields | `extends`, `implements`, interface extension, generic bases, multiple interfaces |
| Java | Public/protected/private/package; static/abstract/final | Static final constants and mutable fields | `extends`, `implements`, interface extension, generic bases, multiple interfaces |
| PHP | Public/protected/private; static/abstract/final | Class constants, ordinary/static fields, module constant | `extends`, `implements`, multiple interface parents |
| C# | Public/protected/private/internal; static/abstract/virtual | Const/static readonly members and mutable fields | Base class and interface inheritance/implementation |
| C++ | Public/protected/private; static/virtual/pure virtual/final/const | Const/constexpr and grouped constants; named initializers; mutable fields | Multiple bases |
| C | External/static/inline functions | Ordinary/const struct fields and module constant stay out of text | No class inheritance syntax |
| Kotlin | Public/protected/private/internal; abstract/open; companion methods | Companion constants, ordinary property, module constant | Base constructor and interface implementation |
| Swift | Public/private/fileprivate/internal; static/class/final | Static let constants and mutable properties | Base class, protocol inheritance/conformance |
| Scala | Public/protected/private; abstract/final; object methods | Uppercase val constants and mutable var | `extends`, `with`, trait extension |
| Ruby | Public/protected/private; singleton method; variadic method | Class constants and `private_constant` metadata | Base class and an `include` example |
| Rust | Public/private/restricted access; associated/const/unsafe functions | Associated constants and module constant | Supertraits and explicit trait impls |
| Go | Exported/unexported functions and receiver methods | Struct field and module constant stay out of text | Embedded interfaces; no inferred struct implementation |
| Elixir | `def`, `defp`, `defmacro`, `defmacrop`; defaults | Module attribute stays out of the outline | No class inheritance syntax |
| Lua | Local functions, table functions, colon methods, variadics | Local/table values stay out of the outline | No class inheritance syntax |
| HTML/CSS | Forms/templates/selectors/media/keyframes | No structural declarations | Not applicable |

Text output references are saved under `tests/testdata/output/` as
`syntax.<extension>.txt` (native) and `syntax.<extension>.simple.txt`.
The tests state reviewed expectations independently of these generated files.
Public-only filtering applies to methods; top-level functions remain included.
JavaScript has no class `const` keyword: uppercase static names follow the
outline's naming convention, without claiming runtime immutability.

Native Rust output uses common modifiers and omits function `const`, restricted
`pub(...)`, and ABI syntax. Simple const modifiers, access
metadata, public filtering, associated constants, and trait edges are checked.
Ruby `include` is only a source example; mixin edges are not inferred.

## Source validity audit (2026-10-25)

All 55 source fixtures parse without Tree-sitter errors. Grammar parsing alone
does not establish type correctness or runtime validity. Each fixture is checked
independently: many deliberately reuse names such as `Sample` and `Reader`.

| Validation actually run | Files | Result and context |
| --- | --- | --- |
| Python 3.11.0 `ast.parse` and `compile` | 3 | Passed; modules were not executed |
| Node.js 22.21.1 `--input-type=module --check` | 4 | Passed, including exports and private class members |
| TypeScript 5.9.3 parser and strict type checker | 6 | Passed with ES2022, JSX preserve, an ambient `Base` for `sample.ts`/`sample.tsx`, and JSX intrinsic-element declarations |
| PHP 8.1.32 `-n -l` | 4 | Passed; this includes the intersection type in `contracts.php` |
| `javac` 17.0.6 | 4 | Passed, with an empty external `Base` supplied for `sample.java` |
| Microsoft C# compiler 4.8.9221.0 (C# 5), library target | 4 | Passed, with an empty external `Base` supplied for `sample.cs` |

The audit corrected missing `super()` calls in the derived constructors in
`sample.js`, `sample.ts`, and `sample.tsx`. The JS constructor was also executed
with a supplied `Base` and checked to retain its input value. TypeScript's
[derived-constructor rule](https://www.typescriptlang.org/docs/handbook/2/classes)
requires this initialization. `sample.cpp` now declares `count` inside its class
before its out-of-class definition, consistent with the
[C++ member-declaration rule](https://learn.microsoft.com/bs-latn-ba/cpp/error-messages/compiler-errors-2/compiler-error-c2509?view=msvc-140).
The reviewed C++ outline and its saved output include the added declaration.

Native compiler/interpreter validation was not available for C, C++, Go,
Elixir, Kotlin, Lua, Ruby, Rust, Scala, or Swift. HTML/CSS were not checked with
a dedicated standards validator. Their complete compiler/validator acceptance
remains **unknown**; source review and Tree-sitter parsing are the evidence here.
Uncertain constructs were compared with the following primary documentation:

| Language | Checked rules and source |
| --- | --- |
| C/C++ | C99 `static inline` ([WG14 rationale](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n937.pdf)); C++11 `final` ([Microsoft C++](https://learn.microsoft.com/en-us/cpp/cpp/final-specifier?view=msvc-170)) |
| Go | Struct/interface embedding and method declarations ([language specification](https://golang.org/ref/spec)) |
| Elixir | Defaults, private functions, public/private macros ([Kernel reference](https://elixir.hexdocs.pm/1.15.2/Kernel.html)) |
| Kotlin | Constructors/overrides ([inheritance guide](https://kotlinlang.org/docs/inheritance.html), [specification](https://kotlinlang.org/spec/inheritance.html)); companion members are object instance members ([object declarations](https://kotlinlang.org/docs/object-declarations.html)) |
| Lua | Table/colon methods, local functions and variadics ([Lua 5.4 manual](https://www.lua.org/manual/5.4/manual.html)) |
| Ruby | Constant access directives ([Module reference](https://docs.ruby-lang.org/en/master/Module.html)) |
| Rust | Associated trait items ([traits](https://doc.rust-lang.org/reference/items/traits.html)), restricted visibility ([reference](https://doc.rust-lang.org/nightly/reference/visibility-and-privacy.html?highlight=pub)), and [const functions](https://doc.rust-lang.org/stable/core/keyword.const.html); async examples require edition 2018 or later ([async keyword](https://doc.rust-lang.org/stable/core/keyword.async.html)) |
| Scala | Auxiliary constructors, modifiers and trait inheritance ([Scala 2.13 specification](https://www.scala-lang.org/files/archive/spec/2.13/05-classes-and-objects.html)) |
| Swift | Access rules ([compiler documentation](https://github.com/swiftlang/swift/blob/main/docs/AccessControl.md)); a member may declare higher access than its containing type ([compiler contributor's explanation](https://forums.swift.org/t/small-inconsistency-with-public-private-access-modifiers/56188)) |
| HTML/CSS | Void elements and templates ([HTML standard](https://html.spec.whatwg.org/multipage/syntax.html)); custom properties and fallbacks ([CSS specification](https://www.w3.org/TR/css-variables/)) |

Some fixtures are source fragments, not standalone applications. In particular:

- Several `sample.*` fixtures refer to an external `Base` class.
- TSX needs JSX element declarations from its application or framework.
- `edge-cases.go` refers to a `Sample` type supplied by its package context.
- `sample.lua` expects a `Sample` table. `contracts.lua` deliberately calls an
  arbitrary `require_relative` global to test that it is not treated as a Lua
  import; the fixture does not claim this function is a Lua builtin.
- `contracts.php` refers to external `A`/`B` types. Its intersection syntax is
  supported starting with PHP 8.1 ([PHP type declarations](https://www.php.net/manual/en/language.types.declarations.php)).

Rust outline normalization remains covered by `test_language_syntax.py` and
`test_language_styles.py`.
