import re

from wizlets.demos import words


def test_no_word_is_lost_or_cut_between_pieces():
    book = "The dog didn't bark.\nThe  dog slept, the end\n" * 7
    for size in range(1, 60):
        pieces = words.split(book, size)
        assert "".join(pieces) == book
        assert words.combine(map(words.count, pieces)) == words.count(book)


def test_counting_ignores_case_and_punctuation():
    assert words.count("Holmes! 'Holmes,' said I--don't, HOLMES. 221B") == {
        "holmes": 3,
        "said": 1,
        "i": 1,
        "don't": 1,
        "b": 1,
    }


def test_the_pieces_add_up_to_the_whole_book():
    demo = words.demo()
    total = words.combine(map(demo.function, demo.items))
    assert total == words.count("".join(demo.items))
    assert total["holmes"] > 400
    assert re.match(r"[\d,]+ words, [\d,]+ different ones. The top 10: the ", demo.wrap_up([total]))


def test_the_book_comes_without_the_project_gutenberg_name():
    assert "gutenberg" not in "".join(words.demo().items).lower()
