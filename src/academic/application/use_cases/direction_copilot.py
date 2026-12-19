import json
import os
import re
from datetime import datetime, timezone
from uuid import UUID

from src.infrastructure.ai.openai_compatible_client import OpenAICompatibleChatClient


class DirectionCopilotService:
    def __init__(self, metrics_repository, ai_client: OpenAICompatibleChatClient | None = None):
        self._metrics = metrics_repository
        self._ai = ai_client or OpenAICompatibleChatClient()

    def execute(self, tenant_id: UUID) -> dict:
        metrics = self._metrics.get_metrics(tenant_id)
        alerts = self._deterministic_alerts(metrics)
        summary = self._deterministic_summary(metrics)
        recommendations: list[dict] = []
        mode = "DETERMINISTIC"

        consent = os.getenv("EDUNOVA_AI_ALLOW_AGGREGATE_BUSINESS_DATA", "false").strip().lower() == "true"
        provider = os.getenv("EDUNOVA_AI_COPILOT_PROVIDER", "auto").strip().lower()
        if consent and provider in {"auto", "groq", "openrouter", "qwen", "mistral"}:
            prompt = (
                "Analyse uniquement ces indicateurs agrégés EduNova. Ils ne contiennent aucun nom, "
                "email, identifiant ou donnée individuelle. N'invente aucun chiffre, seuil, cause ou fait. "
                "Ne prends aucune décision. Réponds en JSON: "
                "{recommendations: [{metric_key: string, action: string sans chiffre}]}. "
                "Chaque metric_key doit être une clé de premier niveau existant dans les données. "
                "Limite à 4 recommandations concrètes et prudentes. Données: "
                + json.dumps(metrics, ensure_ascii=False, separators=(",", ":"))
            )
            result = self._ai.generate_json(prompt, provider=provider)
            if isinstance(result, dict):
                raw_recommendations = result.get("recommendations", [])
                if isinstance(raw_recommendations, list):
                    for item in raw_recommendations[:4]:
                        if not isinstance(item, dict):
                            continue
                        key = item.get("metric_key")
                        action = self._safe_text(item.get("action"), 300)
                        if isinstance(key, str) and key in metrics and action and not re.search(r"\d", action):
                            recommendations.append({
                                "metric_key": key,
                                "evidence": metrics[key],
                                "action": action,
                                "source": "AI_AGGREGATE_ANALYSIS",
                            })
                if recommendations:
                    mode = "AI_AGGREGATE"
        if not recommendations:
            recommendations = self._deterministic_recommendations(metrics)
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "analysis_mode": mode,
            "data_scope": "AGGREGATED_ONLY",
            "external_ai_consent_enabled": consent,
            "human_approval_required": True,
            "summary": summary,
            "metrics": metrics,
            "alerts": alerts,
            "recommendations": recommendations,
            "limitations": [
                "Aucune donnée nominative ou individuelle n'est transmise au fournisseur IA.",
                "Les alertes sont des signaux à vérifier, pas des décisions automatiques.",
                "Les recommandations ne modifient aucun dossier, paiement ou statut.",
            ],
        }

    @staticmethod
    def _safe_text(value, maximum: int) -> str:
        if not isinstance(value, str):
            return ""
        return " ".join(value.split())[:maximum]

    @staticmethod
    def _deterministic_summary(metrics: dict) -> str:
        return (
            f"L'établissement compte {metrics['active_students']} élèves actifs et "
            f"{metrics['active_enrollments']} inscriptions actives. "
            f"{metrics['pending_document_requests']} dossiers administratifs attendent une décision, "
            f"{metrics['pending_leave_requests']} demandes de congé restent à traiter."
        )

    @staticmethod
    def _deterministic_alerts(metrics: dict) -> list[dict]:
        alerts = []
        if metrics["pending_document_requests"]:
            alerts.append({
                "key": "PENDING_DOCUMENT_REQUESTS", "severity": "WARNING",
                "title": "Dossiers administratifs en attente",
                "description": f"{metrics['pending_document_requests']} demandes de documents attendent un traitement.",
                "evidence_key": "pending_document_requests",
            })
        if metrics["pending_leave_requests"]:
            alerts.append({
                "key": "PENDING_LEAVE_REQUESTS", "severity": "WARNING",
                "title": "Demandes de congé à traiter",
                "description": f"{metrics['pending_leave_requests']} demandes de congé sont en attente.",
                "evidence_key": "pending_leave_requests",
            })
        if metrics["expired_pending_invitations"]:
            alerts.append({
                "key": "EXPIRED_INVITATIONS", "severity": "INFO",
                "title": "Invitations expirées non clôturées",
                "description": f"{metrics['expired_pending_invitations']} invitations ont dépassé leur date limite sans changement de statut.",
                "evidence_key": "expired_pending_invitations",
            })
        if metrics["overpaid_open_charges_count"]:
            alerts.append({
                "key": "OVERPAID_CHARGES", "severity": "CRITICAL",
                "title": "Écart de paiement à vérifier",
                "description": f"{metrics['overpaid_open_charges_count']} frais ouverts présentent un montant confirmé supérieur au montant attendu.",
                "evidence_key": "overpaid_open_charges_count",
            })
        if metrics["overdue_charges_by_currency"]:
            alerts.append({
                "key": "OVERDUE_CHARGES", "severity": "WARNING",
                "title": "Impayés échus",
                "description": "Des frais échus conservent un solde restant dû.",
                "evidence_key": "overdue_charges_by_currency",
            })
        return alerts

    @staticmethod
    def _deterministic_recommendations(metrics: dict) -> list[dict]:
        recommendations = []
        if metrics["pending_document_requests"]:
            recommendations.append({
                "metric_key": "pending_document_requests",
                "evidence": metrics["pending_document_requests"],
                "action": "Affecter les dossiers en attente à un agent du secrétariat et suivre leur traitement.",
                "source": "RULE_BASED",
            })
        if metrics["pending_leave_requests"]:
            recommendations.append({
                "metric_key": "pending_leave_requests",
                "evidence": metrics["pending_leave_requests"],
                "action": "Examiner les demandes de congé et consigner chaque décision avec son motif.",
                "source": "RULE_BASED",
            })
        if metrics["expired_pending_invitations"]:
            recommendations.append({
                "metric_key": "expired_pending_invitations",
                "evidence": metrics["expired_pending_invitations"],
                "action": "Révoquer ou renouveler les invitations expirées après vérification du destinataire.",
                "source": "RULE_BASED",
            })
        if metrics["overdue_charges_by_currency"]:
            recommendations.append({
                "metric_key": "overdue_charges_by_currency",
                "evidence": metrics["overdue_charges_by_currency"],
                "action": "Vérifier les soldes échus puis préparer un plan de relance conforme aux règles de l'établissement.",
                "source": "RULE_BASED",
            })
        return recommendations
