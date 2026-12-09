"""CODEGEN resolution strategy — generate and execute reusable Python adapter functions."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

from sagai_mid.llm.client import LLMClient
from sagai_mid.llm.schemas import AdapterCode, LLMResult, SchemaMapping

logger = logging.getLogger(__name__)


class CodegenError(Exception):
    """Raised when adapter code fails to compile, execute, or validate."""


class CodegenResolver:
    """Resolve schema mismatches by generating a reusable Python adapter function.

    The strategy is two LLM calls:
    1. Generate a ``SchemaMapping`` (reuses ``DirectResolver.generate_mapping()``)
    2. Generate ``AdapterCode`` from that mapping (this class)

    The resulting function is compiled once, cached, and executed for every request.
    """

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm = llm_client

    async def generate_adapter(
        self,
        source_schema: dict,
        target_schema: dict,
        schema_mapping: SchemaMapping,
    ) -> LLMResult:
        """Ask the LLM to generate a Python adapter function."""
        content = self._build_adapter_content(source_schema, target_schema, schema_mapping)
        return await self._llm.parse(
            model_class=AdapterCode,
            system_prompt_file="generate_adapter.txt",
            user_content=content,
            temperature=0.0,
        )

    @staticmethod
    def compile_adapter(adapter_code: AdapterCode) -> Callable[[dict], dict]:
        """Compile the generated adapter code and return the named function.

        Raises:
            CodegenError: If the code has syntax errors or the function name
                is not found in the compiled namespace.
        """
        namespace: dict = {"__builtins__": __builtins__}
        try:
            exec(adapter_code.function_code, namespace)  # noqa: S102
        except SyntaxError as exc:
            raise CodegenError(f"Failed to compile adapter code: {exc}") from exc

        func = namespace.get(adapter_code.function_name)
        if func is None:
            raise CodegenError(
                f"Function '{adapter_code.function_name}' not found in compiled namespace"
            )
        return func

    @staticmethod
    def execute_adapter(func: Callable[[dict], dict], source_data: dict) -> dict:
        """Execute a compiled adapter function on source data.

        Raises:
            CodegenError: If the function raises an error or returns a non-dict.
        """
        try:
            result = func(source_data)
        except Exception as exc:
            raise CodegenError(f"Adapter function raised an error: {exc}") from exc

        if not isinstance(result, dict):
            raise CodegenError(
                f"Adapter function expected dict return, got {type(result).__name__}"
            )
        return result

    @staticmethod
    def validate_adapter(adapter_code: AdapterCode) -> bool:
        """Compile the adapter, run it on ``test_input``, and compare with ``expected_output``.

        Returns ``False`` on any error or output mismatch (never raises).
        """
        try:
            func = CodegenResolver.compile_adapter(adapter_code)
            test_input = json.loads(adapter_code.test_input)
            expected_output = json.loads(adapter_code.expected_output)
            result = CodegenResolver.execute_adapter(func, test_input)
            return result == expected_output
        except (CodegenError, Exception):
            return False

    # -- content builder -----------------------------------------------------

    @staticmethod
    def _build_adapter_content(
        source_schema: dict,
        target_schema: dict,
        schema_mapping: SchemaMapping,
    ) -> str:
        return json.dumps(
            {
                "source_schema_name": schema_mapping.source_schema_name,
                "source_schema": source_schema,
                "target_schema_name": schema_mapping.target_schema_name,
                "target_schema": target_schema,
                "schema_mapping": schema_mapping.model_dump(mode="json"),
            },
            indent=2,
        )
