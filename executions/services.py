"""Transactional service functions for test execution creation and snapshots."""

from django.db import transaction
from django.utils import timezone
from testsuites.models import TestSuiteCase
from .models import ExecutionSuite, TestExecution, TestExecutionResult


def create_execution_with_snapshots(
    *,
    project,
    name,
    suites,
    assigned_users,
    environment,
    priority,
    notes,
    started_by,
):
    """Create a TestExecution and snapshot every unique TestCase across selected suites."""
    with transaction.atomic():
        execution = TestExecution.objects.create(
            project=project,
            name=name,
            environment=environment,
            priority=priority,
            notes=notes,
            status=TestExecution.STATUS_IN_PROGRESS,
            started_by=started_by,
            started_at=timezone.now(),
        )
        if assigned_users:
            execution.assigned_users.set(assigned_users)

        seen_case_ids = set()
        order_counter = 1

        for suite in suites:
            ExecutionSuite.objects.create(execution=execution, suite=suite)
            suite_cases = (
                TestSuiteCase.objects.filter(suite=suite)
                .select_related("test_case")
                .prefetch_related("test_case__steps")
                .order_by("order", "id")
            )
            for sc in suite_cases:
                tc = sc.test_case
                if tc.pk in seen_case_ids or tc.is_archived:
                    continue
                seen_case_ids.add(tc.pk)

                steps_data = [
                    {
                        "step_number": s.step_number,
                        "action": s.action,
                        "expected_result": s.expected_result,
                        "test_data": s.test_data,
                    }
                    for s in tc.steps.all().order_by("step_number", "id")
                ]

                TestExecutionResult.objects.create(
                    execution=execution,
                    test_case=tc,
                    order=order_counter,
                    case_id_snapshot=tc.case_id,
                    title_snapshot=tc.title,
                    description_snapshot=tc.description,
                    preconditions_snapshot=tc.preconditions,
                    expected_result_snapshot=tc.expected_result,
                    priority_snapshot=tc.priority,
                    case_type_snapshot=tc.case_type,
                    steps_snapshot=steps_data,
                    status=TestExecutionResult.STATUS_NOT_RUN,
                )
                order_counter += 1

        return execution
