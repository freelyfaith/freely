"""Print the synthetic impact report; no corpus, credentials or actual translation."""
import json

from prototype.decision_lifecycle import Proposal, digest, divine_name_fixture


def main():
    ledger, source, ids = divine_name_fixture()
    ledger.propose(Proposal("name@1", "P", source, "name", "NAME-A", "synthetic primary policy"))
    scope = ledger.confirm_scope("name@1", ids[:990], ids[990:], [], "source-reviewer")
    initial = ledger.preview_impact("name@1", scope, ledger.head)
    reviewed = ledger.confirm_materiality(digest(initial), "source-reviewer")
    ledger.adopt(digest(initial), reviewed, "steward", ledger.head)
    ledger.propose(Proposal("name@2", "P", source, "name", "NAME-B", "synthetic bounded change", "name@1"))
    scope = ledger.confirm_scope("name@2", ids[:990], ids[990:], [], "source-reviewer")
    plan = ledger.preview_impact("name@2", scope, ledger.head)
    report = ledger.impact_report(digest(plan))
    impacted = dict(plan.affected)
    tier_name = {1: "mechanical", 2: "targeted", 3: "full"}
    print(json.dumps({
        "kind": "synthetic_impact_preview_only",
        "source": source,
        "governance": ledger.head,
        "plan": digest(plan),
        "candidate_occurrences": len(report["included_occurrences"]) + len(report["excluded_occurrences"]) + len(report["unresolved_occurrences"]),
        "affected_occurrences": len(report["affected_occurrences"]),
        "excluded_occurrences": len(report["excluded_occurrences"]),
        "affected_renderings": len(report["affected_artifacts"]),
        "unaffected_primary_renderings": sum(a.profile == "P" and a.id not in impacted for a in ledger.artifacts.values()),
        "unaffected_other_profile_artifacts": sum(a.profile == "Q" and a.id not in impacted for a in ledger.artifacts.values()),
        "minimum_tier_counts": {tier_name[tier]: sum(v == tier for v in impacted.values()) for tier in (1, 2, 3)},
        "reviewer_minutes": None,
        "note": "Unknown until actual reviewer capacity/measurements; no scholarly review, no corpus counts, no real decision adoption.",
        "impact_report": report,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
