from wizlets.scheduler import Scheduler


def test_pieces_go_out_in_order_and_the_job_finishes():
    jobs = Scheduler(3)
    assert [jobs.next_piece("ana", 0), jobs.next_piece("bo", 0)] == [0, 1]
    assert jobs.complete("bo", 1, 1).accepted
    assert jobs.next_piece("bo", 1) == 2
    assert jobs.complete("bo", 2, 2).accepted
    assert not jobs.finished
    assert jobs.complete("ana", 0, 3).accepted
    assert jobs.finished


def test_pieces_that_are_already_done_never_go_out():
    jobs = Scheduler(4, done={0, 2})
    assert [jobs.next_piece("ana", 0), jobs.next_piece("bo", 0)] == [1, 3]
    assert jobs.next_piece("cy", 0) is None
    jobs.complete("ana", 1, 1)
    assert not jobs.finished
    jobs.complete("bo", 3, 1)
    assert jobs.finished


def test_a_leaving_wizlet_gives_its_piece_back_first_in_line():
    jobs = Scheduler(3)
    jobs.next_piece("ana", 0)
    assert jobs.leave("ana") == [0]
    assert jobs.next_piece("bo", 1) == 0


def test_an_answer_after_leaving_is_ignored():
    jobs = Scheduler(1)
    jobs.next_piece("ana", 0)
    jobs.leave("ana")
    assert not jobs.complete("ana", 0, 1).accepted
    assert not jobs.finished


def test_idle_wizlets_double_up_on_stragglers_but_not_too_early():
    jobs = Scheduler(1, min_straggle_seconds=2)
    jobs.next_piece("slow", 0)
    assert jobs.next_piece("fast", 1) is None
    assert jobs.next_piece("fast", 2) == 0
    assert jobs.next_piece("third", 9) is None  # two copies is enough


def test_only_the_first_copy_counts():
    jobs = Scheduler(1)
    jobs.next_piece("slow", 0)
    jobs.next_piece("fast", 5)
    assert jobs.complete("fast", 0, 6).accepted
    assert not jobs.complete("slow", 0, 7).accepted
    assert jobs.durations == [1]


def test_a_copy_leaving_does_not_requeue_the_piece():
    jobs = Scheduler(1)
    jobs.next_piece("slow", 0)
    jobs.next_piece("fast", 5)
    assert jobs.leave("fast") == []
    assert not jobs.pending
    assert jobs.complete("slow", 0, 6).accepted


def test_a_silent_wizlet_loses_its_piece():
    jobs = Scheduler(1, lease_seconds=60, max_copies=1)
    jobs.next_piece("stuck", 0)
    assert jobs.next_piece("bo", 59) is None
    assert jobs.next_piece("bo", 61) == 0


def test_errors_are_retried_and_then_fail_the_job():
    jobs = Scheduler(1, max_attempts=2)
    jobs.next_piece("ana", 0)
    assert not jobs.fail("ana", 0).job_failed
    jobs.next_piece("bo", 1)
    assert jobs.fail("bo", 0).job_failed
