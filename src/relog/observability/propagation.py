"""Same-file error propagation analysis between locally defined functions."""

import ast

from relog.observability.models import LocalCallSite
from relog.parser.models import ParsedModule


def find_same_file_propagation(
    tree: ast.AST,
    module: ParsedModule,
) -> list[LocalCallSite]:
    """Identify call sites where locally defined functions call each other within try/except blocks."""
    local_func_names = {f.name for f in module.functions}
    call_sites: list[LocalCallSite] = []

    for caller in module.functions:
        for try_block in caller.try_blocks:
            # Check if any handler in this try block logs
            handler_has_logging = any(len(h.logging_calls) > 0 for h in try_block.handlers)

            # Check calls inside this try block body
            for call in try_block.calls_in_body:
                # If target is a locally defined function
                callee = call.call_name
                if callee in local_func_names and callee != caller.name:
                    call_sites.append(
                        LocalCallSite(
                            caller_func=caller.name,
                            callee_func=callee,
                            line=call.line_start,
                            is_inside_try=True,
                            enclosing_handler_has_logging=handler_has_logging,
                        )
                    )

    return call_sites

