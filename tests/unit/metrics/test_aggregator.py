"""Pruebas unitarias para aggregator."""

from altamira_gen.metrics.aggregator import median_int_list


def test_empty_list_returns_zero():
    assert median_int_list([]) == 0.0


def test_single_element():
    assert median_int_list([42]) == 42.0


def test_odd_list_median():
    assert median_int_list([1, 3, 5]) == 3.0


def test_even_list_median():
    # median of [2, 4] = 3.0
    assert median_int_list([2, 4]) == 3.0


def test_unsorted_list():
    assert median_int_list([5, 1, 3]) == 3.0
