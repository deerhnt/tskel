"""Extract semantic values from a native function node.

Examples:
    python examples/extends/parsing/inspect_function.py
    python -m examples.extends.parsing.inspect_function
"""

from tskel import create_handler, parse_source


def main() -> None:
    """Print typed parameters and their defaults without parsing rendered text."""
    source = 'def greet(value: int = 1) -> str:\n    return "café"\n'.encode("utf-8")
    handler = create_handler("py")
    parsed = parse_source(source, handler)
    function = next(node for node in parsed.tree.root_node.named_children if handler.is_function_node(node))
    member = handler.parse_function(function, parsed.source)
    if member is not None:
        print(member.name, member.type_name)
        for parameter in member.parameter_declarations:
            print(parameter.name, parameter.type_name, parameter.default_value)
    print(ascii(parsed.source[function.start_byte:function.end_byte].decode("utf-8")))


if __name__ == "__main__":
    main()
