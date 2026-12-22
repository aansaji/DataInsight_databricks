# Claude API layer with rule-based fallback and full call logging.
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import pandas as pd

from datainsight import db
from datainsight.claude.prompts import CHART_PLAN_SYSTEM, ROLE_GUIDANCE, SUMMARY_SYSTEM
from datainsight.models import ClaudeLog, User

logger = logging.getLogger("datainsight.claude")


class ClaudeLayer:
    def __init__(self, user: Optional[User] = None):
        self.user = user
        self.enabled = False
        self.client = None
        try:
            from anthropic import Anthropic
            api_key = None
            try:
                from config import Config
                api_key = Config.CLAUDE_API_KEY
            except Exception:
                pass
            if api_key:
                self.client = Anthropic(api_key=api_key)
                self.enabled = True
        except Exception:  # anthropic not installed or no key
            self.enabled = False

    # ---------------------------------------------------------------- public
    def plan_chart(self, columns: List[str], dtypes: Dict[str, str],
                   stats: Dict[str, Any], request_text: str, role: str) -> Dict[str, Any]:
        """Return a validated chart plan. Logs every call."""
        context = {
            "columns": columns,
            "dtypes": dtypes,
            "stats": stats,
            "role": role,
            "request": request_text,
        }
        plan = self._call("chart_plan", context, self._plan_via_claude, self._plan_fallback)
        plan = self._validate_plan(plan, columns, dtypes)
        return plan

    def summarize(self, columns: List[str], dtypes: Dict[str, str],
                  stats: Dict[str, Any], masked_samples: Dict[str, list],
                  role: str, chart_plan: Dict[str, Any]) -> str:
        """Return a role-tailored summary. Logs every call."""
        context = {
            "columns": columns,
            "dtypes": dtypes,
            "stats": stats,
            "masked_samples": masked_samples,
            "role": role,
            "chart_plan": chart_plan,
        }
        return self._call("summary", context,
                          lambda c: self._summarize_via_claude(c),
                          lambda c: self._summarize_fallback(c))

    # ---------------------------------------------------------------- internal
    def _call(self, prompt_type: str, context: Dict[str, Any],
              real_fn, fallback_fn) -> Any:
        request_summary = self._request_summary(prompt_type, context)
        if self.enabled and self.client is not None:
            try:
                result = real_fn(context)
                self._log(prompt_type, request_summary, "ok", str(result)[:300])
                return result
            except Exception as exc:  # pragma: no cover - network errors
                logger.warning("Claude call failed, using fallback: %s", exc)
                self._log(prompt_type, request_summary, f"fallback: {exc}", "")
                return fallback_fn(context)
        self._log(prompt_type, request_summary, "fallback: claude disabled", "")
        return fallback_fn(context)

    def _plan_via_claude(self, context: Dict[str, Any]) -> Dict[str, Any]:
        user_msg = (CHART_PLAN_SYSTEM + "\n\nROLE: " + context["role"] +
                    "\nREQUEST: " + context["request"] +
                    "\nCOLUMNS: " + json.dumps(context["columns"]) +
                    "\nDTYPES: " + json.dumps(context["dtypes"]) +
                    "\nSTATS: " + json.dumps(context["stats"], default=str))
        msg = self.client.messages.create(  # type: ignore[attr-defined]
            model="claude-3-5-sonnet-20241022",
            max_tokens=400,
            system=CHART_PLAN_SYSTEM,
            messages=[{"role": "user", "content": user_msg}],
        )
        text = "".join(block.text for block in msg.content if hasattr(block, "text"))
        return json.loads(text)

    def _summarize_via_claude(self, context: Dict[str, Any]) -> str:
        guidance = ROLE_GUIDANCE.get(context["role"], "")
        user_msg = (SUMMARY_SYSTEM + "\n\nROLE: " + context["role"] + "\n" + guidance +
                    "\nCOLUMNS: " + json.dumps(context["columns"]) +
                    "\nDTYPES: " + json.dumps(context["dtypes"]) +
                    "\nSTATS: " + json.dumps(context["stats"], default=str) +
                    "\nMASKED SAMPLES: " + json.dumps(context["masked_samples"], default=str) +
                    "\nCHART PLAN: " + json.dumps(context["chart_plan"], default=str))
        msg = self.client.messages.create(  # type: ignore[attr-defined]
            model="claude-3-5-sonnet-20241022",
            max_tokens=300,
            system=SUMMARY_SYSTEM,
            messages=[{"role": "user", "content": user_msg}],
        )
        return "".join(block.text for block in msg.content if hasattr(block, "text"))

    def _plan_fallback(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Rule-based chart engine (emergency fallback only)."""
        columns = context["columns"]
        dtypes = context["dtypes"]
        numeric = [c for c in columns if dtypes.get(c) in ("int64", "float64", "int", "float")]
        categorical = [c for c in columns if c not in numeric]
        if numeric and categorical:
            return {"chart_type": "bar", "x": categorical[0], "y": numeric[0],
                    "aggregation": "sum",
                    "title": f"{numeric[0]} by {categorical[0]}",
                    "reasoning": "Rule-based fallback: bar chart of numeric by category."}
        if numeric:
            return {"chart_type": "line", "x": None, "y": numeric[0],
                    "aggregation": None,
                    "title": f"Overview of {numeric[0]}",
                    "reasoning": "Rule-based fallback: line view of a numeric column."}
        return {"chart_type": "table", "x": None, "y": None, "aggregation": None,
                "title": "Table view",
                "reasoning": "Rule-based fallback: no chartable columns."}

    def _summarize_fallback(self, context: Dict[str, Any]) -> str:
        columns = context["columns"]
        role = context["role"]
        guidance = ROLE_GUIDANCE.get(role, "")
        stats = context.get("stats", {})
        lines = [f"This table contains {len(columns)} column(s): {', '.join(columns)}.",
                 f"Role context: {guidance}"]
        numeric = [c for c in columns if stats.get(c) and "mean" in str(stats.get(c))]
        if numeric:
            lines.append(f"Numeric column(s) available for charting: {', '.join(numeric)}.")
        return " ".join(lines)

    def _validate_plan(self, plan: Dict[str, Any],
                       columns: List[str], dtypes: Dict[str, str]) -> Dict[str, Any]:
        valid_types = {"bar", "line", "pie", "scatter", "table"}
        if plan.get("chart_type") not in valid_types:
            plan["chart_type"] = "table"
        for axis in ("x", "y"):
            if plan.get(axis) and plan[axis] not in columns:
                plan[axis] = None
        if plan.get("aggregation") not in ("sum", "avg", "count", "min", "max", None):
            plan["aggregation"] = None
        return plan

    def _log(self, prompt_type: str, request_summary: str,
             status: str, response_summary: str) -> None:
        if db is None:
            return
        try:
            entry = ClaudeLog(
                user_id=self.user.id if self.user else None,
                prompt_type=prompt_type,
                request_summary=request_summary[:500],
                response_summary=response_summary[:500],
            )
            db.session.add(entry)
            db.session.commit()
        except Exception:  # pragma: no cover
            db.session.rollback()

    @staticmethod
    def _request_summary(prompt_type: str, context: Dict[str, Any]) -> str:
        return (f"{prompt_type}: role={context.get('role')}, "
                f"request={str(context.get('request',''))[:120]}")
