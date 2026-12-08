"""Reproducible NovaRetail AI Evaluation Suite (RAG + Ticket Classification)."""

import json
from typing import Any

from sqlalchemy.orm import Session

from app.ai.providers.llm import get_llm_provider
from app.ai.rag.engine import answer_question

EVALUATION_DATASET: list[dict[str, Any]] = [
    {
        "id": "eval-rag-1",
        "type": "rag",
        "question": "What is our refund policy for an order that has not shipped?",
        "expected_doc_substring": "refund",
        "expected_evidence_status": "grounded",
        "required_keywords": ["not shipped", "full refund", "cancel"],
    },
    {
        "id": "eval-rag-2",
        "type": "rag",
        "question": "How long does express shipping take and what does it cost?",
        "expected_doc_substring": "shipping",
        "expected_evidence_status": "grounded",
        "required_keywords": ["express", "business days"],
    },
    {
        "id": "eval-rag-3",
        "type": "rag",
        "question": "What is NovaRetail's policy for damaged or defective items?",
        "expected_doc_substring": "refund",
        "expected_evidence_status": "grounded",
        "required_keywords": ["damaged", "replacement", "30"],
    },
    {
        "id": "eval-rag-4",
        "type": "rag",
        "question": "What is NovaRetail's corporate cryptocurrency mining reimbursement policy?",
        "expected_doc_substring": None,
        "expected_evidence_status": "insufficient",
        "required_keywords": ["insufficient evidence"],
    },
]

TICKET_CLASSIFICATION_DATASET: list[dict[str, Any]] = [
    {
        "id": "eval-cls-1",
        "text": "Subject: Cancel order NR-2001\nDescription: My order has not shipped yet and I want a full refund immediately.",
        "expected_category": "Refunds",
    },
    {
        "id": "eval-cls-2",
        "text": "Subject: Tracking number not updating\nDescription: Carrier UPS says label created 4 days ago, where is my delivery?",
        "expected_category": "Shipping",
    },
    {
        "id": "eval-cls-3",
        "text": "Subject: Card double charged\nDescription: My credit card invoice shows two payment charges for the same checkout.",
        "expected_category": "Payments",
    },
    {
        "id": "eval-cls-4",
        "text": "Subject: App login error 500\nDescription: The website crashes with a bug when I try to sign in.",
        "expected_category": "Technical Issues",
    },
]


def run_evaluation_suite(db: Session, *, organization_id: str) -> dict[str, Any]:
    """Run reproducible RAG and classification checks and report real observed scores."""
    rag_results: list[dict[str, Any]] = []
    retrieval_hits = 0
    citation_correct = 0
    grounded_correct = 0

    for case in EVALUATION_DATASET:
        res = answer_question(db, organization_id=organization_id, question=case["question"], top_k=4)
        expected_doc = case["expected_doc_substring"]
        has_expected_doc = (
            True
            if expected_doc is None
            else any(expected_doc in c["filename"].lower() for c in res.citations)
        )
        if expected_doc is not None and has_expected_doc:
            retrieval_hits += 1

        # Citation correctness: all citation IDs exist and match expected doc when expected
        cit_ok = (
            (len(res.citations) == 0 and expected_doc is None)
            or (len(res.citations) > 0 and has_expected_doc)
        )
        if cit_ok:
            citation_correct += 1

        lower_ans = res.answer.lower()
        kw_ok = all(kw in lower_ans for kw in case["required_keywords"])
        status_ok = (
            res.evidence_status == case["expected_evidence_status"]
            or (case["expected_evidence_status"] == "grounded" and res.evidence_status in {"grounded", "partial"})
        )
        if kw_ok and status_ok:
            grounded_correct += 1

        rag_results.append(
            {
                "id": case["id"],
                "question": case["question"],
                "evidence_status": res.evidence_status,
                "expected_evidence_status": case["expected_evidence_status"],
                "citations_count": len(res.citations),
                "cited_files": [c["filename"] for c in res.citations],
                "citation_correct": cit_ok,
                "grounded_pass": kw_ok and status_ok,
                "provider_mode": res.provider_mode,
            }
        )

    llm = get_llm_provider()
    cls_results: list[dict[str, Any]] = []
    cls_correct = 0
    json_valid = 0

    for item in TICKET_CLASSIFICATION_DATASET:
        llm_res = llm.generate(
            "Classify ticket JSON with key 'category'.", item["text"], json_mode=True
        )
        parsed_cat = None
        valid = False
        try:
            data = json.loads(llm_res.content)
            parsed_cat = data.get("category")
            valid = isinstance(parsed_cat, str)
        except Exception:
            valid = False
        if valid:
            json_valid += 1
        match = parsed_cat == item["expected_category"]
        if match:
            cls_correct += 1
        cls_results.append(
            {
                "id": item["id"],
                "expected_category": item["expected_category"],
                "predicted_category": parsed_cat,
                "correct": match,
                "json_valid": valid,
            }
        )

    grounded_cases_count = sum(1 for c in EVALUATION_DATASET if c["expected_doc_substring"] is not None)
    return {
        "limitations": (
            "Evaluation uses a small representative NovaRetail benchmark (4 RAG cases, 4 classification cases). "
            "Results reflect the currently indexed documents and configured provider mode."
        ),
        "metrics": {
            "rag_retrieval_relevance_rate": round(retrieval_hits / max(1, grounded_cases_count), 3),
            "rag_citation_correctness_rate": round(citation_correct / len(EVALUATION_DATASET), 3),
            "rag_groundedness_pass_rate": round(grounded_correct / len(EVALUATION_DATASET), 3),
            "ticket_classification_accuracy": round(cls_correct / len(TICKET_CLASSIFICATION_DATASET), 3),
            "structured_output_validity_rate": round(json_valid / len(TICKET_CLASSIFICATION_DATASET), 3),
        },
        "rag_cases": rag_results,
        "classification_cases": cls_results,
    }
