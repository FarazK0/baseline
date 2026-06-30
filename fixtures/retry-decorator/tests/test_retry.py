import pytest
from retry import retry


def test_returns_value_on_success():
    @retry(max_retries=3)
    def fn():
        return 42

    assert fn() == 42


def test_no_retry_needed_calls_once():
    calls = []

    @retry(max_retries=3)
    def fn():
        calls.append(1)
        return "ok"

    fn()
    assert len(calls) == 1


def test_retries_until_success():
    calls = []

    @retry(max_retries=5)
    def fn():
        calls.append(1)
        if len(calls) < 3:
            raise ValueError("not yet")
        return "ok"

    result = fn()
    assert result == "ok"
    assert len(calls) == 3


def test_raises_after_max_retries_exhausted():
    @retry(max_retries=3)
    def fn():
        raise RuntimeError("always fails")

    with pytest.raises(RuntimeError):
        fn()


def test_call_count_equals_max_retries_plus_one():
    calls = []

    @retry(max_retries=3)
    def fn():
        calls.append(1)
        raise ValueError("fail")

    with pytest.raises(ValueError):
        fn()

    assert len(calls) == 4  # 1 initial + 3 retries


def test_only_retries_specified_exceptions():
    @retry(max_retries=5, exceptions=(ValueError,))
    def fn():
        raise TypeError("wrong type — should not be retried")

    with pytest.raises(TypeError):
        fn()


def test_passes_args_and_kwargs():
    @retry(max_retries=2)
    def add(a, b=0):
        return a + b

    assert add(3, b=4) == 7
