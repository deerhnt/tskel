# Custom commands and extension examples

Install tskel with `pip install -e .` from the project directory. These
programs use normal library imports, unchanged tskel options, and main guards.
The combined program imports the policy classes from its sibling examples.

Commands below run from the project directory and explicitly select the existing
sample YAML. From another directory, use absolute program, source, and config
paths. Extension classes do not load configuration or write files.

## Forward options without customization

```bash
python examples/extends/extensions/forward_cli_options.py --help
python examples/extends/extensions/forward_cli_options.py examples/basic/sample.py --config examples/basic/tskel.yaml
```

This custom command delegates directly to `tskel.cli.main()` and has the same
display, write, help, and error behavior as tskel. It defines no second parser.

## Customize extraction using native nodes

```bash
python examples/extends/extensions/custom_extraction.py examples/basic/sample.py --config examples/basic/tskel.yaml --comment 0
```

`SuppressTodoTags` inspects the already parsed native tree. In files declaring
functions or methods, it removes TODO findings while retaining other tags and
extracted values. Tag names are matched without case sensitivity, with or without
line numbers. A FIXME message mentioning TODO is retained. `--comment 0`
hides independent documentation-comment
output so the tag-section change is easy to see. It does not reparse or edit the
tree, and it leaves files without function declarations unchanged.

## Print the native AST directly

```sh
python examples/extends/extensions/print_ast.py examples/basic/sample.py --config examples/basic/tskel.yaml
python -m examples.extends.extensions.print_ast examples/basic/sample.py --config examples/basic/tskel.yaml
```

`AstPrinter.transform()` receives the original parsed source and directly calls:

```python
print(parsed.tree.root_node)
return result
```

This prints tree-sitter's native S-expression for each processed file, for example
`(module (class_definition name: (identifier) body: (block (pass_statement))))`.
There is no custom model, AST traversal, second parse, or retained tree.
The representation shows node types and fields rather than identifier text.
The example prints explicitly inside the extension and leaves the extraction
result unchanged. It does not display the generated context or save with `--output`.

## Collect AST-derived function values for your application

```sh
python examples/extends/extensions/collect_functions.py examples/basic/sample.py --config examples/basic/tskel.yaml
python -m examples.extends.extensions.collect_functions examples/basic/sample.py --config examples/basic/tskel.yaml
```

`FunctionCollector` receives the already parsed AST through `ExtractionTransform`.
It converts each function node to the existing `MemberDeclaration` type using
the matching handler, then returns the original extraction result unchanged.
There is no second parse, file read, or custom result model.

The caller injects one instance and reads it after generation:

```python
collector = FunctionCollector()
result = generate_from_args(["examples/basic/sample.py"], extraction_transform=collector)
for function in collector.functions:
    print(function.name, function.type_name)
    for parameter in function.parameter_declarations:
        print(parameter.name, parameter.type_name, parameter.default_value)
```

The sample displays function and parameter values plus the processed-file count.
The collection includes nested and private functions from every processed file,
independent of standard output visibility settings. Names are not file-qualified.
Create a fresh collector for each independent run. Only detached declarations
are kept, so your program does not need to retain native trees or nodes.
Like the in-process example below, this program does not save files with `--output`.

## Collect classes, inheritance, and members

```sh
python examples/extends/extensions/collect_classes.py examples/basic/sample.py --config examples/basic/tskel.yaml
python -m examples.extends.extensions.collect_classes examples/basic/sample.py --config examples/basic/tskel.yaml
```

`ClassCollector` passes the already parsed tree and original bytes to the
existing `StructureExtractor`. The caller reads `collector.classes` after
`generate_from_args(..., extraction_transform=collector)` returns.
Each item is an existing `ClassDeclaration` with `qualified_name`, `bases`,
`members`, and source byte ranges. No native nodes are retained or reparsed.

Only declarations of kind `class` are collected; interfaces, structs, and other
containers are excluded. Nested names follow the existing extractor's traversal
and qualification rules. Collection disables comments and includes private
members independently of document settings. The standard result is unchanged.
The program displays class names, bases, members, and the processed-file count.
Use a fresh collector per independent run. Like `collect_functions.py`, it does
not save files with `--output`.

## Customize output and save explicitly

```bash
python examples/extends/extensions/custom_output.py examples/basic/sample.py --config examples/basic/tskel.yaml --output ./output/context.txt
python examples/extends/extensions/custom_output.py examples/basic/sample.py --config examples/basic/tskel.yaml --format mermaid
```

Create the destination's parent directory before the first command. The text
document receives `# Application context`; Mermaid and PlantUML remain unchanged.
Normal CLI saving and overwrite rules apply. A segmented run transforms the
index and each returned partition exactly once.

## Consume results in process

```bash
python examples/extends/extensions/generate_in_process.py examples/basic/sample.py --config examples/basic/tskel.yaml --comment 0
python examples/extends/extensions/generate_in_process.py examples/basic/sample.py --config examples/basic/tskel.yaml --output ./output/not-written.txt
```

`generate_from_args()` composes both policies and returns `GenerationResult`.
The program explicitly displays that result and its file count afterward. The
library does not print or save; the second command does not create the named
file. `--output` still affects segmentation and index links when preparing the
returned documents. The program catches library help requests explicitly;
other library exceptions propagate normally.

See [Extension Customization](../../../docs/python/customize_extensions.md) for lifecycle,
metadata responsibilities, errors, and complete-replacement alternatives.
