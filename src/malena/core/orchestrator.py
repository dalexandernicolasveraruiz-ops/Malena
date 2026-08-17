from __future__ import annotations

from malena.core.confirmation import ConfirmationManager
from malena.core.models import ActionResult, AssistantResponse, RouteKind, ToolCall, Utterance
from malena.core.policy import PolicyEngine
from malena.core.ports import Planner, SkillCatalog
from malena.core.router import DeterministicRouter


class Orchestrator:
    def __init__(
        self,
        router: DeterministicRouter,
        skills: SkillCatalog,
        policy: PolicyEngine,
        planner: Planner | None = None,
        minimum_tool_confidence: float = 0.75,
        confirmations: ConfirmationManager | None = None,
    ) -> None:
        if not 0.0 <= minimum_tool_confidence <= 1.0:
            raise ValueError("minimum_tool_confidence must be between 0 and 1")
        self._router = router
        self._skills = skills
        self._policy = policy
        self._planner = planner
        self._minimum_tool_confidence = minimum_tool_confidence
        self._confirmations = confirmations

    def handle(
        self,
        utterance: Utterance,
        *,
        dry_run: bool = False,
        confirmation_token: str | None = None,
    ) -> AssistantResponse:
        route = self._router.route(utterance)
        if route.kind is RouteKind.UNKNOWN and self._planner is not None:
            try:
                route = self._planner.plan(utterance, self._skills.schemas())
            except Exception:
                return AssistantResponse(
                    text="No pude consultar el planificador local de forma segura.",
                    request_id=utterance.id,
                    route_source="planner-error",
                    route_kind=RouteKind.UNKNOWN,
                )

        if route.kind is RouteKind.TOOL and route.confidence < self._minimum_tool_confidence:
            return AssistantResponse(
                text="No tengo suficiente certeza para ejecutar esa orden.",
                request_id=utterance.id,
                route_source=route.source,
                route_kind=RouteKind.UNKNOWN,
            )

        if route.kind is not RouteKind.TOOL or route.call is None:
            return AssistantResponse(
                text=route.response or "No pude interpretar la orden.",
                request_id=utterance.id,
                route_source=route.source,
                route_kind=route.kind,
            )

        skill = self._skills.get(route.call.name)
        if skill is None:
            return AssistantResponse(
                text=f"La habilidad '{route.call.name}' no esta registrada.",
                request_id=utterance.id,
                route_source=route.source,
                route_kind=route.kind,
                call=route.call,
            )

        try:
            arguments = skill.validate(route.call.arguments)
            validated_call = ToolCall(route.call.name, arguments)
        except (TypeError, ValueError) as error:
            return AssistantResponse(
                text=f"Los argumentos de la orden no son validos: {error}",
                request_id=utterance.id,
                route_source=route.source,
                route_kind=route.kind,
                call=route.call,
            )
        except Exception:
            return AssistantResponse(
                text="No pude validar la orden de forma segura.",
                request_id=utterance.id,
                route_source=route.source,
                route_kind=route.kind,
                call=route.call,
            )

        decision = self._policy.evaluate(skill.risk)
        if not decision.allowed:
            return AssistantResponse(
                text=decision.reason,
                request_id=utterance.id,
                route_source=route.source,
                route_kind=route.kind,
                call=validated_call,
            )
        if dry_run:
            return AssistantResponse(
                text=f"Simulacion: ejecutaria {validated_call.name} con {dict(arguments)}",
                request_id=utterance.id,
                route_source=route.source,
                route_kind=route.kind,
                call=validated_call,
            )
        if decision.requires_confirmation and not (
            self._confirmations is not None
            and confirmation_token is not None
            and self._confirmations.consume(confirmation_token, validated_call)
        ):
            challenge = (
                self._confirmations.issue(validated_call)
                if self._confirmations is not None
                else None
            )
            return AssistantResponse(
                text=(
                    "Confirmacion invalida o expirada; se genero una nueva."
                    if confirmation_token is not None and challenge is not None
                    else decision.reason
                ),
                request_id=utterance.id,
                route_source=route.source,
                route_kind=route.kind,
                call=validated_call,
                requires_confirmation=True,
                confirmation_token=None if challenge is None else challenge.token,
                confirmation_expires_at=None if challenge is None else challenge.expires_at,
            )

        try:
            result = skill.execute(arguments)
        except Exception:
            result = ActionResult(False, "La habilidad fallo de forma segura.")
        return AssistantResponse(
            text=result.message,
            request_id=utterance.id,
            route_source=route.source,
            route_kind=route.kind,
            call=validated_call,
            result=result,
        )
