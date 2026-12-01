from unifiedsec.soar import PlaybookRunner, PlaybookStep


def test_playbook_runner_defaults_to_dry_run_and_redacts_audit():
    runner = PlaybookRunner()
    called = []

    def isolate_endpoint(parameters, context):
        called.append(parameters["host"])
        return {"token": "secret-token", "host": parameters["host"]}

    runner.register("isolate_endpoint", isolate_endpoint)
    steps = [
        PlaybookStep(
            name="isolate suspicious host",
            action="isolate_endpoint",
            parameters={"host": "workstation-7", "api_token": "secret-token"},
            requires_approval=True,
        )
    ]

    results = runner.run(steps)

    assert results[0].status == "skipped"
    assert results[0].reason == "dry-run"
    assert called == []
    assert runner.audit_log[0]["parameters"]["api_token"] == "***"


def test_playbook_runner_executes_approved_step():
    runner = PlaybookRunner(dry_run=False)

    def add_indicator(parameters, context):
        context.setdefault("indicators", []).append(parameters["ioc"])
        return {"added": parameters["ioc"]}

    runner.register("add_indicator", add_indicator)
    context = {}
    steps = [
        PlaybookStep(
            name="add known bad hash",
            action="add_indicator",
            parameters={"ioc": "abc123"},
            requires_approval=True,
        )
    ]

    results = runner.run(steps, context=context, approved_steps={"add known bad hash"})

    assert results[0].status == "completed"
    assert context["indicators"] == ["abc123"]
