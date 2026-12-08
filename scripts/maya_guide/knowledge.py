"""Offline knowledge lookup. This module deliberately has no Maya/Qt imports."""
import html
import ast
import json
import re
import unicodedata
from pathlib import Path


def normalize(value):
    value = unicodedata.normalize("NFKC", str(value or ""))
    value = value.split("\t", 1)[0].replace("&", "")
    return re.sub(r"[\W_]+", "", value, flags=re.UNICODE).casefold()


class _PythonCommands(ast.NodeVisitor):
    """Track direct imports in source order without running user callbacks."""
    def __init__(self):
        # Maya's own callbacks often use these existing global imports.
        self.bindings = {"cmds": "maya.cmds", "maya": "maya"}
        self.names = []

    def _reference(self, node):
        if isinstance(node, ast.Name):
            return self.bindings.get(node.id, "")
        if isinstance(node, ast.Attribute):
            owner = self._reference(node.value)
            return owner + "." + node.attr if owner else ""
        return ""

    def _invalidate(self, target):
        if isinstance(target, ast.Name):
            self.bindings.pop(target.id, None)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for item in target.elts:
                self._invalidate(item)
        elif isinstance(target, ast.Starred):
            self._invalidate(target.value)
        elif isinstance(target, (ast.Attribute, ast.Subscript)):
            reference = self._reference(target if isinstance(target, ast.Attribute) else target.value)
            if reference:
                # A mutated Maya module/member cannot establish the identity of
                # later calls. Discard related imports conservatively.
                self.bindings = {name: value for name, value in self.bindings.items()
                                 if not (value == reference or value.startswith(reference + ".")
                                         or reference.startswith(value + "."))}

    def _block(self, statements):
        for statement in statements:
            self.visit(statement)

    def _branches(self, branches):
        incoming = self.bindings.copy()
        outcomes = []
        for branch in branches:
            self.bindings = incoming.copy()
            self._block(branch)
            outcomes.append(self.bindings)
        self.bindings = {name: value for name, value in outcomes[0].items()
                         if all(outcome.get(name) == value for outcome in outcomes[1:])}

    def visit_Import(self, node):
        for alias in node.names:
            name = alias.asname or alias.name.split(".", 1)[0]
            self.bindings.pop(name, None)
            if alias.name == "maya.cmds":
                self.bindings[name] = "maya.cmds" if alias.asname else "maya"

    def visit_ImportFrom(self, node):
        for alias in node.names:
            if alias.name == "*":
                self.bindings.clear()
                continue
            name = alias.asname or alias.name
            self.bindings.pop(name, None)
            if not node.level and (node.module == "maya.cmds" or (node.module == "maya" and alias.name == "cmds")):
                self.bindings[name] = node.module + "." + alias.name

    def visit_Call(self, node):
        reference = self._reference(node.func)
        prefix = "maya.cmds."
        if reference.startswith(prefix) and "." not in reference[len(prefix):]:
            self.names.append(reference[len(prefix):])
        self.generic_visit(node)

    def visit_Assign(self, node):
        self.visit(node.value)
        for target in node.targets:
            self._invalidate(target)

    def visit_AnnAssign(self, node):
        if node.value is not None:
            self.visit(node.value)
            self._invalidate(node.target)

    def visit_AugAssign(self, node):
        self.visit(node.value)
        self._invalidate(node.target)

    def visit_NamedExpr(self, node):
        self.visit(node.value)
        self._invalidate(node.target)

    def visit_Delete(self, node):
        for target in node.targets:
            self._invalidate(target)

    def visit_FunctionDef(self, node):
        self.bindings.pop(node.name, None)

    visit_AsyncFunctionDef = visit_ClassDef = visit_FunctionDef

    def visit_Lambda(self, node):
        pass

    def visit_ListComp(self, node):
        incoming = self.bindings.copy()
        # Only the outer iterable runs in the enclosing scope. All iteration
        # targets are local throughout the comprehension, even before a later
        # generator assigns them; reading such a name can raise UnboundLocalError.
        self.visit(node.generators[0].iter)
        for generator in node.generators:
            self._invalidate(generator.target)
        for index, generator in enumerate(node.generators):
            if index:
                self.visit(generator.iter)
            for condition in generator.ifs:
                self.visit(condition)
        if isinstance(node, ast.DictComp):
            self.visit(node.key)
            self.visit(node.value)
        else:
            self.visit(node.elt)
        # Assignment expressions bind in the containing scope, unlike the
        # comprehension's loop variable; they may have replaced a Maya alias.
        for child in ast.walk(node):
            if isinstance(child, ast.NamedExpr) and isinstance(child.target, ast.Name):
                incoming.pop(child.target.id, None)
        self.bindings = incoming

    visit_SetComp = visit_DictComp = visit_ListComp

    def visit_GeneratorExp(self, node):
        # Creating a lazy generator evaluates only its outer iterable.
        self.visit(node.generators[0].iter)

    def visit_If(self, node):
        self.visit(node.test)
        self._branches((node.body, node.orelse))

    def visit_For(self, node):
        self.visit(node.iter)
        self._invalidate(node.target)
        self._branches((node.body, []))
        self._block(node.orelse)

    visit_AsyncFor = visit_For

    def visit_While(self, node):
        self.visit(node.test)
        self._branches((node.body, []))
        self._block(node.orelse)

    def visit_With(self, node):
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars is not None:
                self._invalidate(item.optional_vars)
        self._block(node.body)

    visit_AsyncWith = visit_With

    def visit_Match(self, node):
        self.visit(node.subject)
        # Captures replace names before guards/bodies run. Failed matches or
        # guards can also leave captures bound, so no later case may trust them.
        for case in node.cases:
            for pattern in ast.walk(case.pattern):
                if type(pattern).__name__ in ("MatchAs", "MatchStar"):
                    self.bindings.pop(pattern.name, None)
                elif type(pattern).__name__ == "MatchMapping":
                    self.bindings.pop(pattern.rest, None)
        branches = [([] if case.guard is None else [case.guard]) + case.body
                    for case in node.cases]
        self._branches(branches + [[]])

    def visit_Try(self, node):
        # An exception can interrupt any assignment in the body. Imports that
        # survive only the successful path are unsafe in exception handlers.
        incoming = self.bindings.copy()
        self._block(node.body)
        self._block(node.orelse)
        outcomes = [self.bindings.copy()]
        for handler in node.handlers:
            self.bindings = {name: value for name, value in incoming.items()
                             if outcomes[0].get(name) == value}
            for child in ast.walk(ast.Module(body=node.body, type_ignores=[])):
                if isinstance(child, ast.Name) and isinstance(child.ctx, (ast.Store, ast.Del)):
                    self.bindings.pop(child.id, None)
                elif isinstance(child, (ast.Import, ast.ImportFrom)):
                    for alias in child.names:
                        self.bindings.pop(alias.asname or alias.name.split(".", 1)[0], None)
            if handler.name:
                self.bindings.pop(handler.name, None)
            self._block(handler.body)
            if handler.name:
                self.bindings.pop(handler.name, None)
            outcomes.append(self.bindings.copy())
        self.bindings = {name: value for name, value in outcomes[0].items()
                         if all(outcome.get(name) == value for outcome in outcomes[1:])}
        self._block(node.finalbody)

    visit_TryStar = visit_Try


def _without_mel_procedures(source):
    """Mask declarations, including nested braces, but keep outside commands."""
    declaration = re.compile(r"\b(?:global\s+)?proc\s+(?:(?:int|float|string|vector|matrix)\s*(?:\[\s*\])?\s+)?[A-Za-z_]\w*\s*\(")
    result = list(source)
    masked_until = 0
    for match in declaration.finditer(source):
        if match.start() < masked_until:
            continue
        end = match.end()
        depth = 1
        while end < len(source) and depth:
            depth += (source[end] == "(") - (source[end] == ")")
            end += 1
        while end < len(source) and source[end].isspace():
            end += 1
        if end < len(source) and source[end] == "{":
            depth = 1
            end += 1
            while end < len(source) and depth:
                depth += (source[end] == "{") - (source[end] == "}")
                end += 1
        else:
            # Incomplete/invalid declaration: do not claim its text is a call.
            end = len(source)
        for index in range(match.start(), end):
            if result[index] != "\n":
                result[index] = " "
        masked_until = end
    return "".join(result)


def command_names(source, language=""):
    """Read Maya call sites, not variable names or arbitrary object methods."""
    if not isinstance(source, str):
        return []
    names = []
    if language != "mel":
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError, RecursionError):
            tree = None
        if tree is not None:
            visitor = _PythonCommands()
            try:
                visitor.visit(tree)
            except RecursionError:
                # Deep custom source must not break hover polling.
                return []
            names = list(dict.fromkeys(visitor.names))
            # A missing sourceType does not turn unmistakable Python bindings
            # back into MEL, especially after a command alias was overwritten.
            python_syntax = (ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign,
                             ast.AugAssign, ast.NamedExpr, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.Attribute)
            if any(isinstance(node, python_syntax) for node in ast.walk(tree)):
                return names
        if language == "python":
            return names
    # MEL permits a command at a statement's start, with arguments or (). Mask
    # literals/comments without interpreting source or treating arguments as calls.
    trivia = r'""".*?"""|\'\'\'.*?\'\'\'|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|/\*.*?\*/|//[^\n]*|\#[^\n]*'
    masked = re.sub(trivia, lambda match: re.sub(r"[^\n]", " ", match.group()), source, flags=re.S)
    masked = _without_mel_procedures(masked)
    for match in re.finditer(r"(?:^|[;{}])\s*([A-Za-z_]\w*)", masked):
        name = match.group(1)
        following = masked[match.end():].lstrip()[:1]
        if following not in ("=", ".", ":", "+", "*", "/", "[", ","):
            names.append(name)
    return list(dict.fromkeys(names))


class KnowledgeBase:
    def __init__(self, directory=None):
        self.directory = Path(directory or Path(__file__).parent / "data")
        self.entries = []
        self.by_id = {}
        self.index = {}
        self.warnings = []
        self.reload()

    def reload(self):
        merged = {}
        self.warnings = []
        for name in ("knowledge.json", "user_knowledge.json"):
            path = self.directory / name
            if not path.exists():
                if name == "knowledge.json":
                    self.warnings.append("缺少内置知识库：" + str(path))
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                if not isinstance(data, dict):
                    raise ValueError("顶层必须是对象")
                if data.get("schema_version") != 1 or not isinstance(data.get("entries"), list):
                    raise ValueError("需要 schema_version: 1 和 entries 数组")
                file_entries = {}
                for entry in data["entries"]:
                    self._validate(entry)
                    file_entries[entry["id"]] = entry
                merged.update(file_entries)
            except (OSError, ValueError, TypeError, KeyError) as error:
                self.warnings.append("{}：{}".format(name, error))
        self.entries = list(merged.values())
        self.by_id = merged
        self.index = {}
        for entry in self.entries:
            for alias in [entry["title"], entry["id"]] + entry["aliases"]:
                key = normalize(alias)
                if key:
                    self.index.setdefault(key, []).append(entry)

    @staticmethod
    def _validate(entry):
        if not isinstance(entry, dict):
            raise ValueError("条目必须是对象")
        for field in ("id", "title", "category", "summary"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise ValueError("条目缺少文本字段 " + field)
        for field in ("aliases", "steps", "tips"):
            if not isinstance(entry.get(field), list) or not all(isinstance(v, str) for v in entry[field]):
                raise ValueError("条目字段必须是文本数组：" + field)
        for field in ("shortcut", "docs"):
            if field in entry and not isinstance(entry[field], str):
                raise ValueError("条目字段必须是文本：" + field)

    def resolve(self, target):
        """Exact identities first; ambiguous aliases yield no fabricated match."""
        groups = [
            command_names(target.get("command", ""), target.get("command_language", "")),
            target.get("identities", []),
            target.get("labels", []),
            target.get("annotations", []),
        ]
        for values in groups:
            candidates = {}
            for value in values:
                for entry in self.index.get(normalize(value), []):
                    candidates[entry["id"]] = entry
            if len(candidates) == 1:
                return next(iter(candidates.values()))
            if len(candidates) > 1:
                return None
        return None

    def search(self, query="", category="全部"):
        words = [normalize(word) for word in query.split() if normalize(word)]
        result = []
        for entry in self.entries:
            if category != "全部" and entry["category"] != category:
                continue
            haystack = normalize(" ".join([entry["title"], entry["summary"], entry["category"]] + entry["aliases"]))
            if all(word in haystack for word in words):
                result.append(entry)
        return result


def render_entry(entry, compact=False):
    esc = html.escape
    parts = ["<h2>{}</h2>".format(esc(entry["title"])),
             '<p style="color:#79cbd6">{}</p>'.format(esc(entry["category"])),
             "<p>{}</p>".format(esc(entry["summary"]))]
    for field, title in (("steps", "怎么用"), ("tips", "注意")):
        values = entry.get(field, [])
        if values:
            parts.append("<b>{}</b><ul>{}</ul>".format(title, "".join("<li>{}</li>".format(esc(v)) for v in values)))
    if entry.get("shortcut"):
        parts.append("<p><b>默认快捷键：</b>{}</p>".format(esc(entry["shortcut"])))
    if compact:
        parts.append('<p style="color:#b4b9c3">在学习面板中搜索可固定阅读 · Esc 关闭</p>')
    elif entry.get("docs", "").startswith("https://help.autodesk.com/"):
        parts.append('<p><a href="{}">Autodesk 官方说明 ↗</a></p>'.format(esc(entry["docs"], quote=True)))
    return "".join(parts)


def render_fallback(target):
    esc = html.escape
    title = next(iter(target.get("labels", [])), "当前控件")
    notes = list(dict.fromkeys(target.get("annotations", [])))
    message = "<h2>{}</h2><p>这个控件暂未收录专门的中文讲解。</p>".format(esc(title))
    if notes:
        message += "<b>Maya 原生提示</b><p>{}</p>".format("<br>".join(esc(v) for v in notes[:2]))
    message += '<p style="color:#b4b9c3">可在学习面板搜索相关功能。原生提示不等于已收录的中文说明。</p>'
    return message
