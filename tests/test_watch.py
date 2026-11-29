from modfactory.watch import watch

SPEC_APPROVAL = "[steps.spec-approval]\nenabled = true\n"


def test_watch_waits_for_a_comment_on_a_waiting_job_then_returns_the_queue(world):
    job = world.start(until="spec-approval", config_text=SPEC_APPROVAL)
    lines: list[str] = []

    def a_comment_arrives(seconds):
        assert seconds == 15
        world.comment(1, "/mfactory approve", "maintainer")

    rows = watch(world.factory, 15, say=lines.append, sleep=a_comment_arrives)
    assert lines == ["watching: 1 job(s) waiting for a person. Checking every 15s"]
    assert rows[0] == ("resume", 1, job, "spec-approval", "a reply is waiting")
