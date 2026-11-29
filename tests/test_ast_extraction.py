# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tskel import ContextGenerator
from tskel.language_handlers import (
    CHandler,
    CppHandler,
    CSharpHandler,
    ElixirHandler,
    GoHandler,
    JavaHandler,
    JavaScriptHandler,
    KotlinHandler,
    LuaHandler,
    PhpHandler,
    PythonHandler,
    RubyHandler,
    RustHandler,
    ScalaHandler,
    SwiftHandler,
    TsxHandler,
    TypeScriptHandler,
    create_default_handlers,
)


class TestConstantExtraction(unittest.TestCase):
    def test_class_constants_are_extracted_without_top_level_constants(self):
        cases = [
            (
                PythonHandler(),
                'sample.py',
                'GLOBAL_RETRIES: int = 1\n'
                'class RetryPolicy:\n'
                '    MAX_RETRIES: int = 3\n'
                '    retry_count: int = 0\n'
                '    def run(self): pass\n',
                '  const MAX_RETRIES: int',
                'GLOBAL_RETRIES',
                'retry_count',
                'run(self)',
            ),
            (
                JavaScriptHandler(),
                'sample.js',
                'const GLOBAL_RETRIES = 1;\n'
                'class RetryPolicy {\n'
                '  static MAX_RETRIES = 3;\n'
                '  retry_count = 0;\n'
                '  run() {}\n'
                '}\n',
                '  const MAX_RETRIES',
                'GLOBAL_RETRIES',
                'retry_count',
                'run()',
            ),
            (
                PhpHandler(),
                'sample.php',
                '<?php\n'
                'const GLOBAL_RETRIES = 1;\n'
                'class RetryPolicy {\n'
                '    public const MAX_RETRIES = 3;\n'
                '    public int $retry_count = 0;\n'
                '    public function run(): void {}\n'
                '}\n',
                '  const MAX_RETRIES',
                'GLOBAL_RETRIES',
                'retry_count',
                'run(): void',
            ),
            (
                JavaHandler(),
                'Sample.java',
                'class RetryPolicy {\n'
                '  public static final int MAX_RETRIES = 3;\n'
                '  private int retryCount = 0;\n'
                '  void run() {}\n'
                '}\n',
                '  const int MAX_RETRIES',
                '',
                'retryCount',
                'run(): void',
            ),
            (
                TypeScriptHandler(),
                'sample.ts',
                'const GLOBAL_RETRIES = 1;\n'
                'class RetryPolicy {\n'
                '  static readonly MAX_RETRIES: number = 3;\n'
                '  retry_count: number = 0;\n'
                '  run(): void {}\n'
                '}\n',
                '  const MAX_RETRIES: number',
                'GLOBAL_RETRIES',
                'retry_count',
                'run(): void',
            ),
        ]

        for handler, filename, source, constant_line, global_constant, ordinary_field, definition in cases:
            with self.subTest(language=handler.extension), TemporaryDirectory() as temp_dir:
                source_path = Path(temp_dir) / filename
                source_path.write_text(source, encoding='utf-8')

                output = ContextGenerator([handler], style="simple").generate([str(source_path)])

            self.assertIn(constant_line, output)
            if global_constant:
                self.assertNotIn(global_constant, output)
            self.assertNotIn(ordinary_field, output)
            self.assertIn(definition, output)


class TestConstructorExtraction(unittest.TestCase):
    def test_parameterized_constructors_are_extracted_for_each_language(self):
        cases = [
            (
                PythonHandler(),
                'sample.py',
                'class RetryPolicy:\n'
                '    def __init__(self, repo: Repository, logger: Logger) -> None:\n'
                '        pass\n',
                '__init__(self, repo: Repository, logger: Logger) -> None',
            ),
            (
                JavaScriptHandler(),
                'sample.js',
                'class RetryPolicy {\n'
                '  /**\n'
                '   * @param {Repository} repo\n'
                '   * @param {Logger} logger\n'
                '   */\n'
                '  constructor(repo, logger) {}\n'
                '}\n',
                'constructor(repo: Repository, logger: Logger)',
            ),
            (
                PhpHandler(),
                'sample.php',
                '<?php class RetryPolicy {\n'
                '  public function __construct(Repository $repo, Logger $logger) {}\n'
                '}\n',
                '__construct(Repository $repo, Logger $logger)',
            ),
            (
                JavaHandler(),
                'RetryPolicy.java',
                'class RetryPolicy {\n'
                '  public RetryPolicy(Repository repo, Logger logger) {}\n'
                '}\n',
                'RetryPolicy(Repository repo, Logger logger)',
            ),
            (
                TypeScriptHandler(),
                'sample.ts',
                'class RetryPolicy {\n'
                '  constructor(repo: Repository, logger: Logger) {}\n'
                '}\n',
                'constructor(repo: Repository, logger: Logger)',
            ),
        ]

        for handler, filename, source, signature in cases:
            with self.subTest(language=handler.extension), TemporaryDirectory() as temp_dir:
                source_path = Path(temp_dir) / filename
                source_path.write_text(source, encoding='utf-8')

                output = ContextGenerator([handler], style="simple").generate([str(source_path)])

            self.assertIn(signature, output)
            constructor_name = signature.split('(', 1)[0]
            self.assertNotIn(f'[public] {constructor_name}(', output)


class TestExpandedLanguageExtraction(unittest.TestCase):
    def test_new_languages_preserve_source_kinds_and_external_method_order(self):
        cases = [
            (
                CHandler(),
                'sample.c',
                'struct Point { int x; };\n'
                'union Data { int i; };\n'
                'enum Color { RED };\n'
                'static const char* fetch(int id, char *buf) { return buf; }\n',
                ['struct Point:', 'union Data:', 'enum Color:', '[static] fetch(int id, char *buf): const char*'],
                [],
            ),
            (
                CppHandler(),
                'sample.cpp',
                'struct Config { static const int LIMIT = 5; };\n'
                'class Service : public Base {\n'
                'public:\n'
                '    static constexpr int MAX = 10;\n'
                '    Service(int a) {}\n'
                '    virtual int run(int x) = 0;\n'
                'private:\n'
                '    void secret();\n'
                '};\n'
                'int Service::run(int x) { return x; }\n',
                [
                    'struct Config:',
                    '  const int LIMIT',
                    'class Service(Base):',
                    '  const int MAX',
                    '  Service(int a)',
                    '  [public, abstract] run(int x): int',
                    '  [private] secret(): void',
                    'Service.run(int x): int',
                ],
                ['Service'],
            ),
            (
                CSharpHandler(),
                'Sample.cs',
                'public interface IRepo { string Find(int id); }\n'
                'public struct Point {}\n'
                'public record UserDto(string Name);\n'
                'public enum Kind { A, B }\n'
                'public class Service : Base, IRepo {\n'
                '    public const int MAX = 3;\n'
                '    public Service(IRepo repo) {}\n'
                '    public static async string Load(int id) { return ""; }\n'
                '}\n',
                [
                    'interface IRepo:',
                    '  [public] Find(int id): string',
                    'struct Point:',
                    'record UserDto:',
                    'enum Kind:',
                    'class Service(Base, IRepo):',
                    '  const int MAX',
                    '  Service(IRepo repo)',
                    '  [public, static, async] Load(int id): string',
                ],
                ['Service'],
            ),
            (
                ElixirHandler(),
                'sample.ex',
                'defmodule MyApp.Service do\n'
                '  def run(id, opts \\\\ []) do\n'
                '    id\n'
                '  end\n'
                '  defp secret(x), do: x\n'
                'end\n',
                ['module MyApp.Service:', '  [public] run(id, opts \\\\ [])', '  [private] secret(x)'],
                [],
            ),
            (
                GoHandler(),
                'sample.go',
                'package main\n'
                'type Service struct { Name string }\n'
                'type Reader interface { Read(p []byte) (int, error) }\n'
                'func NewService(name string) *Service { return nil }\n'
                'func (s *Service) Run(id int) string { return "" }\n',
                [
                    'struct Service:',
                    'interface Reader:',
                    '  [public] Read(p []byte): (int, error)',
                    'NewService(name string): *Service',
                    'Service.Run(id int): string',
                ],
                [],
            ),
            (
                KotlinHandler(),
                'sample.kt',
                'interface Repo {\n'
                '    fun find(id: Int): String\n'
                '}\n'
                'object Constants {\n'
                '    const val TAG: String = "x"\n'
                '}\n'
                'class Service : Base, Repo {\n'
                '    companion object {\n'
                '        const val MAX: Int = 3\n'
                '    }\n'
                '    constructor(id: Int)\n'
                '    override fun find(id: Int): String { return "" }\n'
                '}\n',
                [
                    'interface Repo:',
                    '  [public] find(id: Int): String',
                    'object Constants:',
                    '  const TAG: String',
                    'class Service(Base, Repo):',
                    '  const MAX: Int',
                    '  constructor(id: Int)',
                    '  [public, override] find(id: Int): String',
                ],
                ['Service'],
            ),
            (
                LuaHandler(),
                'sample.lua',
                'function global_fn(a, b) return a end\n'
                'function Service:run(id) return id end\n'
                'function Service.create(cfg) return cfg end\n',
                ['global_fn(a, b)', 'Service:run(id)', 'Service.create(cfg)'],
                [],
            ),
            (
                RubyHandler(),
                'sample.rb',
                'module MyMod\n'
                '  class Service < Base\n'
                '    MAX_RETRIES = 3\n'
                '    def initialize(repo)\n'
                '    end\n'
                '    def self.build(cfg)\n'
                '    end\n'
                '    private\n'
                '    def secret(x)\n'
                '    end\n'
                '  end\n'
                'end\n',
                [
                    'module MyMod:',
                    '  class Service(Base):',
                    '    const MAX_RETRIES',
                    '    initialize(repo)',
                    '    [public, static] build(cfg)',
                    '    [private] secret(x)',
                ],
                ['MyMod.Service'],
            ),
            (
                RustHandler(),
                'sample.rs',
                'pub struct Service { pub count: i32 }\n'
                'pub enum State { Idle, Busy }\n'
                'pub trait Runner {\n'
                '    const MAX: usize = 1;\n'
                '    fn exec(&self, id: u32) -> bool;\n'
                '}\n'
                'impl Service {\n'
                '    pub async fn run(&mut self, name: &str) -> String { String::new() }\n'
                '}\n',
                [
                    'struct Service:',
                    'enum State:',
                    'trait Runner:',
                    '  const MAX: usize',
                    '  [public] exec(&self, id: u32) -> bool',
                    '[async] Service.run(&mut self, name: &str) -> String',
                ],
                [],
            ),
            (
                ScalaHandler(),
                'sample.scala',
                'trait Repo { def find(id: Int): String }\n'
                'object ServiceObj { val MAX: Int = 3 }\n'
                'class Service extends Base with Repo {\n'
                '  val CONST_VAL: Int = 1\n'
                '  def this(id: Int) = this()\n'
                '  private def secret(x: Int): Unit = ()\n'
                '}\n',
                [
                    'trait Repo:',
                    '  [public, abstract] find(id: Int): String',
                    'object ServiceObj:',
                    '  const MAX: Int',
                    'class Service(Base, Repo):',
                    '  const CONST_VAL: Int',
                    '  this(id: Int)',
                    '  [private] secret(x: Int): Unit',
                ],
                ['Service'],
            ),
            (
                SwiftHandler(),
                'sample.swift',
                'protocol Repo { func find(id: Int) -> String }\n'
                'struct Point { let x: Int }\n'
                'class Service: Base, Repo {\n'
                '    static let MAX: Int = 3\n'
                '    init(repo: Repo) {}\n'
                '    public static func create(name: String) -> Service {}\n'
                '}\n'
                'extension Service {\n'
                '    func extra(flag: Bool) -> Void {}\n'
                '}\n',
                [
                    'protocol Repo:',
                    '  [public] find(id: Int) -> String',
                    'struct Point:',
                    'class Service(Base, Repo):',
                    '  const MAX: Int',
                    '  init(repo: Repo)',
                    '  [public, static] create(name: String) -> Service',
                    'Service.extra(flag: Bool) -> Void',
                ],
                ['Service'],
            ),
            (
                TsxHandler(),
                'sample.tsx',
                'export class View extends Base {\n'
                '  static readonly MAX: number = 1;\n'
                '  render(name: string): JSX.Element { return <div>{name}</div>; }\n'
                '}\n',
                ['class View(Base):', '  const MAX: number', ' [public] render(name: string): JSX.Element'],
                ['View'],
            ),
        ]

        for handler, filename, source, expected_lines, expected_classes in cases:
            with self.subTest(language=handler.extension), TemporaryDirectory() as temp_dir:
                root = handler.get_parser().parse(source.encode('utf-8')).root_node
                self.assertFalse(root.has_error, filename)
                source_path = Path(temp_dir) / filename
                source_path.write_text(source, encoding='utf-8')

                result = ContextGenerator([handler], style="simple").generate_with_report([str(source_path)])

            for expected in expected_lines:
                self.assertIn(expected, result.document)
            self.assertEqual(result.class_names, expected_classes)
