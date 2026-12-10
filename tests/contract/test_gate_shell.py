import pytest

from fabrica.adaptadores.gate_shell import GateShell

from .contrato_gate import ContratoGate


@pytest.fixture
def gate() -> GateShell:
    return GateShell()


class TestGateShell(ContratoGate):
    pass
