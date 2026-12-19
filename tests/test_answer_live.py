from src.issue_rag.generation.answer_live import _looks_useful


def test_template_reply_not_useful():
    body = "@someone please follow the issue template. This has been reported..."
    assert _looks_useful(body) is False


def test_pr_link_is_useful():
    body = "This should be fixed by https://github.com/fastapi/fastapi/pull/16418"
    assert _looks_useful(body) is True


def test_code_block_is_useful():
    assert _looks_useful("```python\nprint(1)\n```") is True
