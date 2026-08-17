from __future__ import annotations

from malena.core.models import PolicyDecision, RiskLevel


class PolicyEngine:
    """Central policy. Adapters and models cannot bypass this decision."""

    def evaluate(self, risk: RiskLevel) -> PolicyDecision:
        if risk is RiskLevel.READ_ONLY:
            return PolicyDecision(True, False, "Consulta sin efectos laterales")
        if risk is RiskLevel.LOW:
            return PolicyDecision(True, False, "Accion local y reversible")
        if risk is RiskLevel.MEDIUM:
            return PolicyDecision(True, True, "La accion requiere confirmacion")
        return PolicyDecision(False, False, "Las acciones de riesgo alto estan deshabilitadas")
