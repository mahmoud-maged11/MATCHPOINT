import importlib.util
from pathlib import Path
import pytest

PATH=Path(__file__).resolve().parents[1]/'tools/acceptance/recover_egyincs_same_run.py'
spec=importlib.util.spec_from_file_location('recovery_planner',PATH)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def states():
    return {'egyincs.jobs':'failed','egyincs.lp_course':'failed','gate':'failed',
            'prepare_downstream':'upstream_failed','trigger_downstream':'upstream_failed',
            'wuzzuf.collect':'success','devpost.collect':'success','nti.collect':'success'}


def test_exact_recovery_plan_never_includes_successful_units():
    selected=module.plan_task_ids(states())
    assert set(selected)=={'egyincs.jobs','egyincs.lp_course','gate','prepare_downstream','trigger_downstream'}
    assert not set(selected)&{'wuzzuf.collect','devpost.collect','nti.collect'}


@pytest.mark.parametrize('task,state',[('egyincs.jobs','running'),('wuzzuf.collect','failed'),('gate','success')])
def test_recovery_rejects_changed_or_nonterminal_state(task,state):
    changed=states();changed[task]=state
    with pytest.raises(ValueError):module.plan_task_ids(changed)
