"""Check the boundary between grammar readers and relation fact construction."""

import pytest

from tskel.language_handlers import create_default_handlers


def test_language_handlers_do_not_own_relation_processors():
    for handler in create_default_handlers():
        assert not hasattr(handler, "relation_syntax"), handler.extension
        assert handler.supports_class_relations == (handler.extension not in {"c", "ex", "lua", "html", "css"})


@pytest.mark.parametrize(("extension", "source", "expected"), [
    ("py", "from repo import Repo as Store", [("Repo", "Store", "repo")]),
    ("js", 'import Main, {Repo as Store} from "./repo.js";',
     [("Repo", "Store", "./repo.js"), ("default", "Main", "./repo.js")]),
    ("ts", 'import * as stores from "./repo";', [("*", "stores", "./repo")]),
    ("tsx", 'import "./repo";', [("", "", "./repo")]),
    ("java", "import app.Repo;", [("", "", "app.Repo")]),
    ("rb", 'require_relative "repo"', [("", "", "repo")]),
    ("lua", 'require("repo")', [("", "", "repo")]),
    ("ex", "alias App.Repo", [("", "", "App.Repo")]),
])
def test_handlers_read_import_bindings_without_relation_facts(extension, source, expected):
    handler = next(h for h in create_default_handlers() if h.extension == extension)
    raw = source.encode()
    root = handler.get_parser().parse(raw).root_node
    assert not root.has_error
    bindings = [binding for node in handler.descendants(root)
                for binding in handler.get_import_bindings(node, raw)]
    assert bindings == expected


@pytest.mark.parametrize(("extension", "source", "expected"), [
    ("py", '__all__ = ["Repo", variable, f"{dynamic}"]', [("Repo", "Repo", "")]),
    ("js", 'export {Repo as Store} from "./repo.js";', [("Repo", "Store", "./repo.js")]),
    ("ts", "export class Repo {}", [("Repo", "Repo", "")]),
    ("rs", "use app::Repo;", []),
    ("rs", "pub use app::Repo;", [("pub use app::Repo;", "", "")]),
])
def test_relation_syntax_builds_facts_from_handler_export_bindings(extension, source, expected):
    from tskel.relation.relation_syntax import RelationSyntax

    handler = next(h for h in create_default_handlers() if h.extension == extension)
    raw = source.encode()
    root = handler.get_parser().parse(raw).root_node
    assert not root.has_error
    syntax = RelationSyntax(handler)
    for node in handler.descendants(root):
        bindings = handler.get_export_bindings(node, raw)
        facts = syntax.export_facts(node, raw)
        assert [(fact.target, fact.binding, fact.module) for fact in facts] == bindings
        assert all(fact.kind == "export" and fact.start_byte == node.start_byte for fact in facts)
    assert [binding for node in handler.descendants(root)
            for binding in handler.get_export_bindings(node, raw)] == expected
