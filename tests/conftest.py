import pytest
import tempfile
import shutil
from pathlib import Path


@pytest.fixture
def temp_dir():
    d = tempfile.mkdtemp()
    yield Path(d)
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def sample_text():
    return (
        "LangChain 是一个用于构建 LLM 应用的框架。"
        "它提供了链式调用、Agent、工具集成等能力。"
        "RAG（检索增强生成）是 LangChain 最常见的应用场景之一。"
        "通过将文档向量化存入 ChromaDB，可以实现语义搜索。"
        "DeepSeek 提供了性价比极高的 Chat 和 Embedding API。"
    )
