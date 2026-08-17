from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from malena.automations.models import AutomationDefinition
from malena.core.models import ActionResult
from malena.core.policy import PolicyEngine
from malena.core.ports import Skill
from malena.skills.registry import SkillRegistry


@dataclass(frozen=True, slots=True)
class AutomationResult:
    success: bool
    steps: tuple[ActionResult, ...]
    message: str


@dataclass(frozen=True, slots=True)
class PreparedStep:
    skill: Skill
    arguments: Mapping[str, Any]
    continue_on_error: bool


class AutomationEngine:
    def __init__(self, skills: SkillRegistry, policy: PolicyEngine) -> None:
        self._skills = skills
        self._policy = policy

    def execute(self, definition: AutomationDefinition) -> AutomationResult:
        prepared, failure = self._prepare(definition)
        if failure is not None:
            return failure

        results: list[ActionResult] = []
        failed = False
        for step in prepared:
            try:
                result = step.skill.execute(step.arguments)
            except Exception:
                result = ActionResult(False, "El paso fallo de forma segura")
            results.append(result)
            if not result.success:
                failed = True
                if not step.continue_on_error:
                    return AutomationResult(False, tuple(results), result.message)
        message = "Automatizacion completada con errores" if failed else "Automatizacion completada"
        return AutomationResult(not failed, tuple(results), message)

    def preview(self, definition: AutomationDefinition) -> AutomationResult:
        prepared, failure = self._prepare(definition)
        if failure is not None:
            return failure
        steps = tuple(
            ActionResult(True, f"Ejecutaria {step.skill.name} con {dict(step.arguments)}")
            for step in prepared
        )
        return AutomationResult(True, steps, f"Simulacion de {definition.id}")

    def _prepare(
        self, definition: AutomationDefinition
    ) -> tuple[tuple[PreparedStep, ...], AutomationResult | None]:
        automation_policy = self._policy.evaluate(definition.risk)
        if not automation_policy.allowed or automation_policy.requires_confirmation:
            return (), AutomationResult(False, (), automation_policy.reason)

        risk_order = {"read_only": 0, "low": 1, "medium": 2, "high": 3}
        prepared: list[PreparedStep] = []
        for step in definition.steps:
            skill = self._skills.get(step.action)
            if skill is None:
                result = ActionResult(False, f"Habilidad no registrada: {step.action}")
                return (), AutomationResult(False, (result,), result.message)
            if risk_order[definition.risk.value] < risk_order[skill.risk.value]:
                result = ActionResult(False, f"Riesgo subestimado para {step.action}")
                return (), AutomationResult(False, (result,), result.message)
            decision = self._policy.evaluate(skill.risk)
            if not decision.allowed or decision.requires_confirmation:
                result = ActionResult(False, decision.reason)
                return (), AutomationResult(False, (result,), result.message)
            try:
                arguments = skill.validate(step.arguments)
            except (TypeError, ValueError) as error:
                result = ActionResult(False, f"Paso invalido: {error}")
                return (), AutomationResult(False, (result,), result.message)
            except Exception:
                result = ActionResult(False, "No pude validar el paso de forma segura")
                return (), AutomationResult(False, (result,), result.message)
            prepared.append(PreparedStep(skill, arguments, step.continue_on_error))
        return tuple(prepared), None
