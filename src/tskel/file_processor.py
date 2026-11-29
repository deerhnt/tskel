"""Source-file discovery and the file-input boundary for analysis."""

import os
import re
from fnmatch import fnmatchcase
from collections.abc import Callable, Iterator

from pathspec import GitIgnoreSpec

from .integration.extensions import ExtractionTransform
from .extraction.find_rules import CommentTagExtractor, FindRuleExtractor
from .extraction.source_analyzer import SourceAnalyzer
from .language_parser.parsed_source import parse_source
from .extraction.result import ExtractionResult
from .extraction.ast_walker import AstWalker
from .extraction.comment_extractor import CommentType
from .language_handlers import LanguageHandler
from .language_parser.source_nodes import SourceNodeSearch
from .relation.relation_extractor import RelationExtractor
from .relation.relation_models import RelationConfigure
from .extraction.structure_extractor import StructureExtractor




EXCLUDES_DEFAULT: list[str] = [
    r"(^|/)(build|dist|bundles?|vendors?|coverage|storage|node_modules)(/|$)",
    r"(^|/)\.[^/]+(/|$)",
    r"(^|/)(__pycache__|\.pytest_cache|\.venv|venv|\.eggs|\.egg-info)(/|$)|(^|/)__init__\.py$",
]


class SourcePathFilter:
    """Select source paths using glob inclusion followed by the current regex policy."""

    def __init__(
        self,
        filters: list[str] | None = None,
        excludes: list[str] | None = None,
        disable_excludes_default: bool = False,
        globs: list[str] | None = None,
    ) -> None:
        self._globs = tuple(globs or [])
        self._filter_regexes = self._compile_patterns(filters or [])
        excludes_default = [] if disable_excludes_default else EXCLUDES_DEFAULT
        self._exclude_regexes = self._compile_patterns(excludes_default + (excludes or []))

    def is_path_allowed(self, path: str, base_path: str, is_directory: bool = False) -> bool:
        """Adapt an absolute path to the common relative-path selection operation."""
        relative_path = ""
        if self._requires_path_match(is_directory):
            relative_path = os.path.relpath(path, start=base_path).replace(os.sep, "/")
        return self.is_relative_path_allowed(relative_path, is_directory)

    def is_relative_path_allowed(self, relative_path: str, is_directory: bool = False) -> bool:
        """Apply glob before regex for files; preserve existing directory pruning."""
        if is_directory:
            if self.has_regex_filters:
                return True
            relative_path += "/"
        elif self._globs and not any(fnmatchcase(relative_path, pattern) for pattern in self._globs):
            return False
        if self._filter_regexes:
            return self._matches_any(self._filter_regexes, relative_path)
        return not self._matches_any(self._exclude_regexes, relative_path)

    @property
    def has_regex_filters(self) -> bool:
        return bool(self._filter_regexes)

    @property
    def requires_relative_path(self) -> bool:
        return bool(self._globs or self._filter_regexes or self._exclude_regexes)

    def _compile_patterns(self, patterns: list[str]) -> list[re.Pattern[str]]:
        return [re.compile(pattern) for pattern in patterns]

    def _requires_path_match(self, is_directory: bool) -> bool:
        if is_directory:
            return not self.has_regex_filters and bool(self._exclude_regexes)
        return self.requires_relative_path

    def _matches_any(self, regexes: list[re.Pattern[str]], relative_path: str) -> bool:
        return any(regex.search(relative_path) for regex in regexes)


class GitIgnoreMatcher:
    """Applies root and nested Gitignore rules relative to each rule file."""

    def __init__(self, root: str) -> None:
        self._root = os.path.abspath(root)
        self._specs: dict[str, GitIgnoreSpec | None] = {}

    def is_ignored(self, path: str, is_directory: bool = False) -> bool:
        state: bool | None = None
        start = os.path.dirname(path) if not is_directory else path
        for directory in self._ancestor_directories(start):
            spec = self._load_spec(directory)
            if spec is None:
                continue
            relative_path = os.path.relpath(path, directory).replace(os.sep, "/")
            if is_directory:
                relative_path += "/"
            local_state = self._match_spec(spec, relative_path)
            if local_state is not None:
                state = local_state
        return state is True

    def _load_spec(self, directory: str) -> GitIgnoreSpec | None:
        normalized_directory = os.path.abspath(directory)
        if normalized_directory in self._specs:
            return self._specs[normalized_directory]

        gitignore_path = os.path.join(normalized_directory, ".gitignore")
        if not os.path.isfile(gitignore_path):
            self._specs[normalized_directory] = None
            return None

        with open(gitignore_path, "r", encoding="utf-8", errors="replace") as file_handle:
            spec = GitIgnoreSpec.from_lines(file_handle)
        self._specs[normalized_directory] = spec
        return spec

    def _ancestor_directories(self, start: str) -> list[str]:
        current = os.path.abspath(start)
        directories: list[str] = []
        root = os.path.normcase(self._root)
        while True:
            directories.append(current)
            if os.path.normcase(current) == root:
                break
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
        directories.reverse()
        return [directory for directory in directories if self._is_inside(directory)]

    def _match_spec(self, spec: GitIgnoreSpec, relative_path: str) -> bool | None:
        state: bool | None = None
        for pattern in spec.patterns:
            if pattern.match_file(relative_path):
                state = pattern.include
        return state

    def _is_inside(self, path: str) -> bool:
        try:
            return os.path.commonpath([self._root, path]) == self._root
        except ValueError:
            return False


class FileCollector:
    """Discover supported sources using path selection and Gitignore filtering."""

    def __init__(
        self,
        handlers: list[LanguageHandler],
        exclude_regex: list[str] | None = None,
        disable_gitignore: bool = False,
        path_filter: SourcePathFilter | None = None,
        git_ignore_matcher_factory: Callable[[str], GitIgnoreMatcher] | None = None,
        filters: list[str] | None = None,
        disable_excludes_default: bool = False,
        globs: list[str] | None = None,
    ) -> None:
        self._extensions = {extension for handler in handlers for extension in handler.discovery_file_extensions}
        self._path_filter = (
            path_filter
            if path_filter is not None
            else SourcePathFilter(
                filters=filters, excludes=exclude_regex, disable_excludes_default=disable_excludes_default,
                globs=globs,
            )
        )
        self._git_ignore_matcher_factory = (
            git_ignore_matcher_factory if git_ignore_matcher_factory is not None else GitIgnoreMatcher
        )
        self._disable_gitignore = disable_gitignore

    def collect(self, paths: list[str]) -> list[str]:
        """Collect each selected file once after validating all input paths."""
        if (
            not isinstance(paths, list)
            or not paths
            or any(not isinstance(path, str) or not path.strip() for path in paths)
        ):
            raise ValueError("paths must be a non-empty list of non-blank strings.")
        paths = list(dict.fromkeys(os.path.abspath(path) for path in paths))
        for path in paths:
            if not os.path.isfile(path) and not os.path.isdir(path):
                raise ValueError(f"'{path}' not found.")
        files: list[str] = []
        seen_files: set[str] = set()
        for path in paths:
            for file_path in self._iter_path(path):
                normalized_path = os.path.normcase(file_path)
                if normalized_path not in seen_files:
                    seen_files.add(normalized_path)
                    files.append(file_path)
        return files

    def _iter_path(self, path: str) -> Iterator[str]:
        """Yield accepted paths in traversal order relative to one input root."""
        if os.path.isfile(path):
            if self._path_filter.is_path_allowed(path, os.path.dirname(path)):
                yield path
            return

        matcher = None if self._disable_gitignore else self._git_ignore_matcher_factory(path)
        for root, directories, filenames in os.walk(path):
            relative_root: str | None = None
            if self._path_filter.requires_relative_path:
                relative_root = ""
                if root != path:
                    relative_root = os.path.relpath(root, start=path).replace(os.sep, "/")
            self._prune_directories(root, directories, relative_root, matcher)
            yield from self._iter_source_files(root, filenames, matcher, relative_root)

    def _prune_directories(
        self, root: str, directories: list[str], relative_root: str | None, matcher: GitIgnoreMatcher | None
    ) -> None:
        """Sort and prune os.walk's mutable directory list using the active filters."""
        directories[:] = [
            directory
            for directory in sorted(directories)
            if not self._should_skip_path(
                os.path.join(root, directory),
                (
                    self._join_relative_path(relative_root, directory)
                    if relative_root is not None and not self._path_filter.has_regex_filters
                    else ""
                ),
                matcher,
                is_directory=True,
            )
        ]

    def _iter_source_files(
        self, root: str, filenames: list[str], matcher: GitIgnoreMatcher | None, relative_root: str | None
    ) -> Iterator[str]:
        """Yield supported files accepted by the path filter and Gitignore matcher."""
        for filename in sorted(filenames):
            if os.path.splitext(filename)[1].lower() not in self._extensions:
                continue
            file_path = os.path.join(root, filename)
            relative_path = self._join_relative_path(relative_root, filename) if relative_root is not None else ""
            if not self._should_skip_path(file_path, relative_path, matcher):
                yield file_path

    def _join_relative_path(self, relative_root: str, name: str) -> str:
        return f"{relative_root}/{name}" if relative_root else name

    def _should_skip_path(
        self, path: str, relative_path: str, matcher: GitIgnoreMatcher | None, is_directory: bool = False
    ) -> bool:
        if not self._path_filter.is_relative_path_allowed(relative_path, is_directory):
            return True
        return matcher is not None and matcher.is_ignored(path, is_directory)


class FileProcessor:
    """Reads one source file and returns its structured extraction result."""

    def __init__(
        self,
        handler: LanguageHandler,
        include_comments: bool = False,
        walker: AstWalker | None = None,
        annotator: CommentTagExtractor | None = None,
        comment_types: set[CommentType] | None = None,
        find_rule_extractor: FindRuleExtractor | None = None,
        relation: RelationConfigure | None = None,
        extract_structure: bool = False,
        public_only: bool = False,
        style: str = "auto",
        node_search: SourceNodeSearch | None = None,
        relation_extractor: RelationExtractor | None = None,
        structure_extractor: StructureExtractor | None = None,
        extraction_transform: ExtractionTransform | None = None,
    ) -> None:
        self._handler = handler
        self._analyzer = SourceAnalyzer(
            handler,
            include_comments=include_comments,
            walker=walker,
            annotator=annotator,
            comment_types=comment_types,
            find_rule_extractor=find_rule_extractor,
            relation=relation,
            extract_structure=extract_structure,
            public_only=public_only,
            style=style,
            node_search=node_search,
            relation_extractor=relation_extractor,
            structure_extractor=structure_extractor,
            extraction_transform=extraction_transform,
        )

    def process(self, path: str) -> ExtractionResult:
        """Read and parse a file once, then delegate extraction of detached values."""
        with open(path, "rb") as file_handle:
            parsed = parse_source(file_handle.read(), self._handler)
        return self._analyzer.analyze(parsed, source_name=path)
