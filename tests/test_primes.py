from wizlets.demos.primes import demo, find_primes, summarize


def test_chunk_boundaries():
    assert find_primes((1, 3)) == (1, 2)
    assert find_primes((3, 11)) == (3, 7)
    assert find_primes((48, 53)) == (0, None)


def test_prime_summary():
    job = demo(quick=True)
    results = [job.function(item) for item in job.items]
    assert job.wrap_up(results) == "Found 25 primes. The largest was 97."
    assert summarize([(0, None)]) == "No primes found."
