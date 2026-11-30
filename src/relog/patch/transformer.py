"""LibCST CSTTransformer for safe exception handler instrumentation."""

from collections.abc import Sequence

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider


class HandlerInstrumenter(cst.CSTTransformer):
    """Inserts a safe logger.exception call into a specific ExceptHandler and optional module logger."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(
        self,
        target_line: int,
        need_module_logger: bool = False,
        need_logging_import: bool = False,
        event_message: str = "operation.failed",
    ) -> None:
        super().__init__()
        self.target_line = target_line
        self.need_module_logger = need_module_logger
        self.need_logging_import = need_logging_import
        self.event_message = event_message
        self.handler_instrumented = False

    def leave_ExceptHandler(
        self,
        original_node: cst.ExceptHandler,
        updated_node: cst.ExceptHandler,
    ) -> cst.ExceptHandler:
        pos = self.get_metadata(PositionProvider, original_node)

        # Match handler covering the target line
        if pos.start.line <= self.target_line <= pos.end.line:
            # Construct `logger.exception("<event_message>")\n`
            log_stmt = cst.parse_statement(f'logger.exception("{self.event_message}")\n')

            # Prepend to handler body while preserving comments and existing statements
            if isinstance(updated_node.body, cst.IndentedBlock):
                new_body = (log_stmt, *updated_node.body.body)
                self.handler_instrumented = True
                return updated_node.with_changes(
                    body=updated_node.body.with_changes(body=new_body)
                )

        return updated_node

    def leave_Module(
        self,
        original_node: cst.Module,
        updated_node: cst.Module,
    ) -> cst.Module:
        if not (self.need_module_logger or self.need_logging_import):
            return updated_node

        body = list(updated_node.body)

        # 1. Scan for module docstrings and __future__ imports to determine where imports begin
        start_imports_idx = 0
        for i, stmt in enumerate(body):
            if i == 0 and isinstance(stmt, cst.SimpleStatementLine) and stmt.body:
                first_expr = stmt.body[0]
                if isinstance(first_expr, cst.Expr) and isinstance(first_expr.value, cst.SimpleString):
                    start_imports_idx = 1
                    continue

            if isinstance(stmt, cst.SimpleStatementLine) and stmt.body:
                first_imp = stmt.body[0]
                if isinstance(first_imp, cst.ImportFrom) and first_imp.module:
                    if first_imp.module.value == "__future__":
                        start_imports_idx = i + 1
                        continue

            break

        # 2. Insert `import logging` at top of imports
        if self.need_logging_import:
            import_stmt = cst.parse_statement("import logging\n")
            if isinstance(import_stmt, (cst.SimpleStatementLine, cst.BaseCompoundStatement)):
                body.insert(start_imports_idx, import_stmt)

        # 3. Find the last top-level import statement to place logger after all imports
        last_import_idx = start_imports_idx
        for i, stmt in enumerate(body):
            if isinstance(stmt, cst.SimpleStatementLine) and stmt.body:
                if isinstance(stmt.body[0], (cst.Import, cst.ImportFrom)):
                    last_import_idx = i

        # 4. Insert module logger statement after all imports
        if self.need_module_logger:
            logger_stmt = cst.parse_statement("logger = logging.getLogger(__name__)\n")
            if isinstance(logger_stmt, (cst.SimpleStatementLine, cst.BaseCompoundStatement)):
                insert_pos = last_import_idx + 1 if last_import_idx < len(body) else len(body)
                body.insert(insert_pos, logger_stmt)

        new_body: Sequence[cst.SimpleStatementLine | cst.BaseCompoundStatement] = body
        return updated_node.with_changes(body=new_body)


def transform_source(
    source_code: str,
    target_line: int,
    need_module_logger: bool = False,
    need_logging_import: bool = False,
    event_message: str = "operation.failed",
) -> tuple[str, bool]:
    """Transform source code by instrumenting the target handler using LibCST."""
    module = cst.parse_module(source_code)
    wrapper = MetadataWrapper(module)
    transformer = HandlerInstrumenter(
        target_line=target_line,
        need_module_logger=need_module_logger,
        need_logging_import=need_logging_import,
        event_message=event_message,
    )
    transformed_module = wrapper.visit(transformer)
    return transformed_module.code, transformer.handler_instrumented

