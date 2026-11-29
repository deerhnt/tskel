# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
import importlib
import importlib.util
import inspect
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import tskel
from tskel import ContextGenerator
from tskel.language_handlers import JavaScriptHandler, TypeScriptHandler


class TestLanguageHandlerModules(unittest.TestCase):
    def test_common_bases_and_language_styles_live_in_their_owning_modules(self):
        modules = {
            'tskel.language_parser.language_styles': ('LanguageStyle',),
            'tskel.language_parser.language_syntax': ('LanguageSyntax',),
            'tskel.language_handlers.python_handler': ('PythonStyle',),
            'tskel.language_handlers.ruby_handler': ('RubyStyle',),
            'tskel.language_handlers.php_handler': ('PhpStyle',),
            'tskel.language_handlers.cpp_handler': ('CppStyle',),
            'tskel.language_handlers.swift_handler': ('SwiftStyle',),
            'tskel.language_handlers.ecmascript_handler': ('EcmaScriptHandler', 'JavaScriptStyle'),
        }
        for module_path, class_names in modules.items():
            with self.subTest(module=module_path):
                module = importlib.import_module(module_path)
                for class_name in class_names:
                    self.assertEqual(getattr(module, class_name).__module__, module_path)

    def test_style_base_uses_one_module(self):
        """Keep the common style implementation in one language-parser module."""
        package = importlib.import_module('tskel')
        directory = Path(package.__file__).parent
        self.assertTrue((directory / 'language_parser' / 'language_styles.py').is_file())
        self.assertFalse((directory / 'language_styles.py').exists())
        self.assertFalse((directory / 'language_parser' / 'language_style.py').exists())
        self.assertFalse((directory / 'language_style.py').exists())

    def test_base_class_is_abstract(self):
        language_handler = importlib.import_module('tskel.language_handlers').LanguageHandler

        self.assertTrue(inspect.isabstract(language_handler))

    def test_base_class_is_defined_in_handlers_module(self):
        handlers_module = importlib.import_module('tskel.language_handlers')
        language_handler = getattr(handlers_module, 'LanguageHandler', None)

        self.assertIsNotNone(language_handler)
        self.assertEqual(language_handler.__module__, 'tskel.language_handlers.language_handler')

    def test_handler_separates_declaration_assembly_from_syntax_reading(self):
        """Keep AST reading in one inherited base while preserving the handler API."""
        syntax_module = importlib.import_module('tskel.language_syntax')
        handler_class = tskel.LanguageHandler
        syntax_class = syntax_module.LanguageSyntax

        self.assertTrue(issubclass(handler_class, syntax_class))
        for method in ('field', 'get_parameter_nodes', 'assignment', 'member_call', 'get_import_bindings'):
            with self.subTest(method=method):
                self.assertIn(method, syntax_class.__dict__)
                self.assertIs(getattr(handler_class, method), getattr(syntax_class, method))
        for method in ('parse_function', 'parse_attributes', 'build_func_signature'):
            with self.subTest(method=method):
                self.assertIn(method, handler_class.__dict__)
                self.assertNotIn(method, syntax_class.__dict__)

    def test_each_language_handler_has_a_dedicated_module(self):
        handlers_module = importlib.import_module('tskel.language_handlers')
        package_spec = importlib.util.find_spec('tskel.language_handlers')
        handlers = {
            'python_handler': 'PythonHandler',
            'javascript_handler': 'JavaScriptHandler',
            'php_handler': 'PhpHandler',
            'java_handler': 'JavaHandler',
            'typescript_handler': 'TypeScriptHandler',
            'tsx_handler': 'TsxHandler',
            'html_handler': 'HtmlHandler',
            'css_handler': 'CssHandler',
            'c_handler': 'CHandler',
            'cpp_handler': 'CppHandler',
            'c_sharp_handler': 'CSharpHandler',
            'elixir_handler': 'ElixirHandler',
            'go_handler': 'GoHandler',
            'kotlin_handler': 'KotlinHandler',
            'lua_handler': 'LuaHandler',
            'ruby_handler': 'RubyHandler',
            'rust_handler': 'RustHandler',
            'scala_handler': 'ScalaHandler',
            'swift_handler': 'SwiftHandler',
        }

        self.assertIsNotNone(package_spec.submodule_search_locations)
        for module_name, class_name in handlers.items():
            with self.subTest(module=module_name):
                module_path = f'tskel.language_handlers.{module_name}'
                self.assertIsNotNone(importlib.util.find_spec(module_path))
                handler_module = importlib.import_module(module_path)
                handler_class = getattr(handler_module, class_name)
                self.assertTrue(issubclass(handler_class, handlers_module.LanguageHandler))
                self.assertEqual(handler_class.__module__, module_path)
                self.assertIs(getattr(tskel, class_name), handler_class)

    def test_default_handlers_match_registered_handler_classes(self):
        handlers_module = importlib.import_module('tskel.language_handlers')
        handlers = handlers_module.create_default_handlers()

        self.assertEqual(
            tuple(type(handler) for handler in handlers),
            handlers_module.HANDLER_CLASSES,
        )
        self.assertEqual(len(handlers), 19)
        all_suffixes = [ext for handler in handlers for ext in handler.file_extensions]
        self.assertEqual(len(all_suffixes), 26)
        self.assertEqual(len(set(all_suffixes)), 26)
        self.assertNotIn('.scss', all_suffixes)

    def test_duplicate_file_extension_registration_raises_value_error(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate file extension'):
            ContextGenerator([JavaScriptHandler(), JavaScriptHandler()], style="simple")

    def test_base_visibility_defaults_to_public_outside_python(self):
        handler = JavaScriptHandler()
        root = handler.get_parser().parse(b'class Demo { _internal() {} }\n').root_node
        method_node = next(
            node for node in root.children[0].children[-1].children
            if node.type == 'method_definition'
        )

        self.assertEqual(handler.get_visibility(method_node, b'class Demo { _internal() {} }\n'), 'public')

    def test_shared_superclass_extraction_preserves_javascript_and_typescript_output(self):
        cases = [
            (JavaScriptHandler(), 'child.js'),
            (TypeScriptHandler(), 'child.ts'),
        ]

        for handler, filename in cases:
            with self.subTest(language=handler.extension), TemporaryDirectory() as temp_dir:
                source_path = Path(temp_dir) / filename
                source_path.write_text('class Child extends Parent {}\n', encoding='utf-8')

                output = ContextGenerator([handler], style="simple").generate([str(source_path)])

            self.assertIn('class Child(Parent):', output)


class TestRelationModules(unittest.TestCase):
    """Verify relation implementations live in one importable package."""

    def test_relation_package_contains_implementation_modules(self):
        package_spec = importlib.util.find_spec('tskel.relation')
        self.assertIsNotNone(package_spec)
        self.assertIsNotNone(package_spec.submodule_search_locations)
        modules = {
            'relation_models': 'RelationConfigure',
            'relation_extractor': 'RelationExtractor',
            'relation_resolver': 'RelationResolver',
            'relation_syntax': 'RelationSyntax',
        }
        for module_name, class_name in modules.items():
            with self.subTest(module=module_name):
                module_path = f'tskel.relation.{module_name}'
                module = importlib.import_module(module_path)
                self.assertEqual(getattr(module, class_name).__module__, module_path)
